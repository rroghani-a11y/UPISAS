# Experiment Runner configuration for the evaluation.
# EXPERIMENT picks one experiment of experiments.py, SCENARIOS and REPETITIONS make it smaller.
import csv
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

from ConfigValidator.Config.Models.FactorModel import FactorModel
from ConfigValidator.Config.Models.OperationType import OperationType
from ConfigValidator.Config.Models.RunTableModel import RunTableModel
from EventManager.EventSubscriptionController import EventSubscriptionController
from EventManager.Models.RunnerEvents import RunnerEvents

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from experiments import EXPERIMENTS, STRATEGIES
from UPISAS.adaptation_loop import LAST_TICK, run_loop
from UPISAS.exemplars.crowdnav import CrowdNav

# Settings
NAME = os.environ.get("EXPERIMENT", "default_start")
EXPERIMENT = EXPERIMENTS[NAME]
REPETITIONS = int(os.environ.get("REPETITIONS", EXPERIMENT["repetitions"]))
KAFKA_RESTART_RUNS = 8    # Kafka needs more memory with every run

# The running CrowdNav, names as in its docker-compose.yml
IMAGE = os.environ.get("CROWDNAV_IMAGE", "crowdnav-fas2024-crowdnav")
NETWORK = "fas-net"
CONTAINER = "crowdnav-scenario"

# Scenarios by name
SCENARIOS = {s["name"]: s for s in json.load(open(HERE / "scenarios" / f"{EXPERIMENT['scenarios']}.json"))}
if "SCENARIOS" in os.environ:
    SCENARIOS = {name: SCENARIOS[name] for name in os.environ["SCENARIOS"].split(",")}


# ---------- Helpers ----------
def docker(*arguments):
    return subprocess.run(["docker", *arguments], capture_output=True, text=True)


# Every run has its own seed
def seed_of(strategy, scenario, repetition):
    return EXPERIMENT["seeds"][strategy] + 100 * repetition + int(scenario[-3:])


# Rows of a log file up to the last tick of a run
def read_log(path):
    with open(path) as file:
        return [row for row in csv.DictReader(file) if int(row["tick"]) <= LAST_TICK]


# ---------- Experiment Runner ----------
class RunnerConfig:
    ROOT_DIR = HERE
    name = NAME
    results_output_path = HERE / "experiments"
    operation_type = OperationType.AUTO
    time_between_runs_in_ms = 1000
    experiment_path = None

    def __init__(self):
        EventSubscriptionController.subscribe_to_multiple_events([
            (RunnerEvents.BEFORE_RUN, self.before_run),
            (RunnerEvents.START_RUN, self.start_run),
            (RunnerEvents.INTERACT, self.interact),
            (RunnerEvents.STOP_RUN, self.stop_run),
            (RunnerEvents.POPULATE_RUN_DATA, self.populate_run_data),
        ])
        self.run_table_model = None
        self.runs_started = 0

    # One row per scenario, strategy and repetition
    def create_run_table_model(self):
        self.run_table_model = RunTableModel(
            factors=[
                FactorModel("scenario", list(SCENARIOS)),
                FactorModel("strategy", list(EXPERIMENT["seeds"])),
                FactorModel("repetition", list(range(REPETITIONS))),
            ],
            data_columns=["status", "seed", "median", "mean", "p90", "finished_trips", "commands", "route_requests"],
            shuffle=True,
        )
        return self.run_table_model

    def before_run(self):
        # CrowdNav's own container would write into the same Kafka
        docker("stop", "crowdnav")
        docker("rm", "-f", CONTAINER)
        if self.runs_started > 0 and self.runs_started % KAFKA_RESTART_RUNS == 0:
            docker("restart", "kafka")
            time.sleep(30)
            docker("restart", "http-server")
            time.sleep(10)
        self.runs_started += 1

    # Writes the scenario file, starts CrowdNav with it and creates the strategy
    def start_run(self, context):
        row, run_dir = context.run_variation, context.run_dir.resolve()
        self.seed = seed_of(row["strategy"], row["scenario"], row["repetition"])
        scenario = {"seed": self.seed, "start": EXPERIMENT["start"], "events": SCENARIOS[row["scenario"]]["events"]}
        with open(run_dir / "scenario.json", "w") as file:
            json.dump(scenario, file)

        docker("run", "-d", "--name", CONTAINER, "--network", NETWORK,
               "-v", f"{HERE}/scenario_player.py:/scenario_player.py:ro", "-v", f"{run_dir}:/run",
               "--entrypoint", "python", IMAGE, "/scenario_player.py")

        exemplar = CrowdNav()
        self.started = exemplar.start_run()
        self.strategy = STRATEGIES[row["strategy"]](exemplar)

    # The MAPE-K loop, the step strategy had a round every two seconds as in our first report
    def interact(self, context):
        self.last_tick, self.commands = None, []
        if self.started:
            pause = 2 if context.run_variation["strategy"] == "step" else 1
            self.last_tick, self.commands = run_loop(self.strategy, pause)

    # CrowdNav never stops by itself
    def stop_run(self, context):
        with open(context.run_dir / "crowdnav.log", "w") as file:
            file.write(docker("logs", CONTAINER).stdout)
        docker("rm", "-f", CONTAINER)

    # Fills one row of the run table
    def populate_run_data(self, context):
        with open(context.run_dir / "commands.json", "w") as file:
            json.dump(self.commands, file, indent=1)
        if self.last_tick is None or self.last_tick < LAST_TICK:
            return {"status": "error", "seed": self.seed}

        overheads = [float(trip["overhead"]) for trip in read_log(context.run_dir / "trips.csv")]
        requests = read_log(context.run_dir / "route_requests.csv")
        return {
            "status": "ok",
            "seed": self.seed,
            "median": round(statistics.median(overheads), 4),
            "mean": round(statistics.mean(overheads), 4),
            "p90": round(statistics.quantiles(overheads, n=10, method="inclusive")[-1], 4),
            "finished_trips": len(overheads),
            "commands": len(self.commands),
            "route_requests": requests[-1]["route_requests"],
        }
