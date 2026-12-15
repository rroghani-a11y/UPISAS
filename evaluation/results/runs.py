# Reads the run tables in data/, used by analysis.py and figures.py.
import csv
import statistics
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Runs per strategy and scenario in each experiment
REPETITIONS = {
    "default_start": 5,
    "mistuned_start": 5,
    "second_server": 5,
    "middle_row": 4,
    "switching_test": 3,
}

# Strategies in the data that the report does not use
NOT_USED = {("switching_test", "reactive")}


def read_table(name):
    with open(HERE / "data" / f"{name}.csv") as file:
        return list(csv.DictReader(file))


# The finished runs of an experiment
def read_runs(experiment):
    return [run for run in read_table(experiment)
            if run["status"] == "ok" and (experiment, run["strategy"]) not in NOT_USED]


# {scenario: {strategy: mean over its runs}}, only scenarios where no strategy misses a run
def scenario_means(runs, column, repetitions):
    values = defaultdict(lambda: defaultdict(list))
    for run in runs:
        if run[column] != "":
            values[run["scenario"]][run["strategy"]].append(float(run[column]))

    strategies = {run["strategy"] for run in runs}
    means = {}
    for scenario in sorted(values):
        per_strategy = values[scenario]
        if all(len(per_strategy[strategy]) == repetitions for strategy in strategies):
            means[scenario] = {strategy: statistics.mean(per_strategy[strategy]) for strategy in strategies}
    return means


# One column of the scenarios, for example their traffic level
def scenario_column(runs, column):
    return {run["scenario"]: run[column] for run in runs}


# Difference between two strategies in every scenario
def differences(means, first, second):
    return {scenario: value[first] - value[second] for scenario, value in means.items()}


# Mean, standard error and number of scenarios below zero
def summary(values):
    values = list(values)
    error = statistics.stdev(values) / len(values) ** 0.5
    return statistics.mean(values), error, sum(value < 0 for value in values)
