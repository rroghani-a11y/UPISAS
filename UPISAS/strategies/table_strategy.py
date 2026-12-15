# Our strategy: a table with one router configuration per traffic level.
# The number of cars picks the row, and the row is sent again when CrowdNav does not run it.
import time

from UPISAS.strategy import Strategy

# The table, found in simulation before the evaluation
TABLE = {
    "light": {
        "freshness_cut_off_value": 2000,
        "edge_average_influence": 200,
        "max_speed_and_length_factor": 1.27,
        "re_route_every_ticks": 29,
        "route_random_sigma": 0.21,
    },
    "middle": {
        "freshness_cut_off_value": 1800,
        "edge_average_influence": 97,
        "max_speed_and_length_factor": 1.26,
        "re_route_every_ticks": 31,
        "route_random_sigma": 0.24,
    },
    "heavy": {
        "freshness_cut_off_value": 4520,
        "edge_average_influence": 375,
        "max_speed_and_length_factor": 1.03,
        "re_route_every_ticks": 13,
        "route_random_sigma": 0.21,
    },
}

# Settings
LIGHT_UP_TO = 500     # cars
HEAVY_FROM = 950      # cars
HOLD_TICKS = 300      # shortest time between two level changes
FIRST_TICK = 20       # commands sent earlier can get lost
RESEND_PAUSE = 2.5    # seconds, a command needs about 1 s to show up in the monitor


# Traffic level for a number of cars
def level_of(cars):
    if cars >= HEAVY_FROM:
        return "heavy"
    if cars <= LIGHT_UP_TO:
        return "light"
    return "middle"


# True when CrowdNav runs every value of the target
def runs_target(configs, target):
    return all(abs(configs[knob] - value) < 1e-9 for knob, value in target.items())


class TableStrategy(Strategy):

    def __init__(self, exemplar, table=TABLE):
        super().__init__(exemplar)
        self.table = table
        self.start_values = None    # router values at the start of the run
        self.level = None           # traffic level in force
        self.level_since = None     # tick of the last level change
        self.target = None          # router values we want now
        self.last_send = 0          # time of our last command

    def analyze(self):
        configs = self.knowledge.monitored_data["configs"][-1]
        tick = self.knowledge.monitored_data["car_stats"][-1]["step"]
        if tick < FIRST_TICK:
            return False

        # Remember what CrowdNav started with, the car count is not ours
        if self.start_values is None:
            self.start_values = dict(configs)
            del self.start_values["total_car_counter"]

        # Pick the traffic level, but do not change it again too soon
        new_level = level_of(configs["total_car_counter"])
        if self.level is None:
            self.set_level(new_level, tick)
        elif new_level != self.level and tick - self.level_since >= HOLD_TICKS:
            self.set_level(new_level, tick)

        # Repair step: adapt only when CrowdNav does not run our target
        if runs_target(configs, self.target):
            return False
        # Our last command may still be on its way
        return time.time() - self.last_send >= RESEND_PAUSE

    def set_level(self, level, tick):
        print(f"[Table] tick {tick}: level {level}")
        self.level = level
        self.level_since = tick
        # Start values with the row on top, and never any exploration
        self.target = {**self.start_values, **self.table[level], "exploration_percentage": 0.0}

    def plan(self):
        configs = self.knowledge.monitored_data["configs"][-1]
        # CrowdNav needs all nine values, the number of cars is only copied
        self.knowledge.plan_data = {**self.target, "total_car_counter": configs["total_car_counter"]}
        self.last_send = time.time()
        return True
