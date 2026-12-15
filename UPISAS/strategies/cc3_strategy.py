import math
import time

from UPISAS.strategy import Strategy
import requests
import UPISAS
import UPISAS.strategy as base_strategy

REQUEST_TIMEOUT = 10   # seconds, so a stuck server cannot freeze the loop


class TimeoutRequests:
    # the same requests calls that UPISAS makes, with a timeout added
    exceptions = requests.exceptions

    @staticmethod
    def get(*args, **kwargs):
        kwargs.setdefault("timeout", REQUEST_TIMEOUT)
        return requests.get(*args, **kwargs)

    @staticmethod
    def put(*args, **kwargs):
        kwargs.setdefault("timeout", REQUEST_TIMEOUT)
        return requests.put(*args, **kwargs)


UPISAS.requests = TimeoutRequests          # used by GET (monitor)
base_strategy.requests = TimeoutRequests   # used by PUT (execute)

# every computed route costs points, so we re-route only every 1,000 ticks and keep one setting most of the run
# after a big fall out of heavy traffic (300 cars or more below a peak of 950 or more) the cut-off drops from
# 1,800 to 500 for 1,500 ticks, so travel times measured in the heavy traffic lose their weight sooner
# the peak is the highest car count since the start or the last switch
ROUTER_KNOBS = [
    "exploration_percentage",
    "re_route_every_ticks",
    "route_random_sigma",
    "average_edge_duration_factor",
    "max_speed_and_length_factor",
    "freshness_cut_off_value",
    "freshness_update_factor",
    "edge_average_influence",
]

MIN_STEP = 20          # commands before CrowdNav's first poll at tick 10 can get lost
RESEND_PAUSE = 2.5     # seconds between resends if configs still differ
DROP_TRIGGER = 300     # car fall below the peak that starts the short-memory window
MIN_PEAK = 950         # only falls out of heavy traffic count (950 is where the heavy row of CC2Strategy starts)
RISE_CANCEL = 150      # car rise above the lowest count that ends the window early
RECOVER_TICKS = 1500   # length of the window (3 times the 500-tick cut-off), not tuned
HOLD_TICKS = 100       # at least this many ticks between two switches

ROWS = {
    "normal": {
        "exploration_percentage": 0.0,
        "average_edge_duration_factor": 1,
        "freshness_update_factor": 10,
        "freshness_cut_off_value": 1800,
        "edge_average_influence": 97,
        "max_speed_and_length_factor": 1.26,
        "re_route_every_ticks": 1000,
        "route_random_sigma": 0.24,
    },
    "recover": {
        "exploration_percentage": 0.0,
        "average_edge_duration_factor": 1,
        "freshness_update_factor": 10,
        "freshness_cut_off_value": 500,
        "edge_average_influence": 97,
        "max_speed_and_length_factor": 1.26,
        "re_route_every_ticks": 1000,
        "route_random_sigma": 0.24,
    },
}


def number(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def same_value(a, b):
    a, b = number(a), number(b)
    return a is not None and b is not None and abs(a - b) < 1e-9


class CC3Strategy(Strategy):
    def __init__(self, exemplar):
        super().__init__(exemplar)
        self.reset()

    def reset(self):
        self.mode = None
        self.mode_since = None
        self.peak_cars = None
        self.trough_cars = None
        self.target = None
        self.last_send = 0.0
        self.last_step = None
        self.sent = False

    def monitor(self, endpoint_suffix="monitor", with_validation=False, verbose=False):
        try:
            return super().monitor(endpoint_suffix, with_validation=False, verbose=verbose)
        except Exception as e:
            print("[CC3] monitor failed, retrying:", repr(e))
            return False

    def execute(self, adaptation=None, endpoint_suffix="execute", with_validation=False):
        try:
            return super().execute(adaptation, endpoint_suffix, with_validation=False)
        except Exception as e:
            print("[CC3] execute failed, retrying:", repr(e))
            return False

    def set_mode(self, mode, step):
        self.mode = mode
        self.mode_since = step
        new = dict(ROWS[mode])
        new["re_route_every_ticks"] = int(round(float(new["re_route_every_ticks"])))
        self.target = new
        self.sent = False  # a new row always goes out at least once

    def analyze(self):
        try:
            stats = self.knowledge.monitored_data["car_stats"][-1]
            configs = self.knowledge.monitored_data["configs"][-1]
            step = number(stats["step"])
        except (KeyError, IndexError, TypeError):
            return False
        if not isinstance(configs, dict) or step is None:
            return False

        if self.last_step is not None and step < self.last_step:
            self.reset()
        self.last_step = step

        if step < MIN_STEP:
            return False

        cars = number(configs.get("total_car_counter"))
        if cars is not None and cars <= 0:
            cars = None

        if self.target is None:
            # wait only for a car count (we must copy it), a missing knob in the reading does not block us
            if cars is None:
                return False
            self.peak_cars = cars
            self.trough_cars = cars
            self.set_mode("normal", step)
            return True

        if cars is not None:
            if self.mode == "normal":
                if cars > self.peak_cars:
                    self.peak_cars = cars
                elif (self.peak_cars >= MIN_PEAK and cars <= self.peak_cars - DROP_TRIGGER
                      and step - self.mode_since >= HOLD_TICKS):
                    self.trough_cars = cars
                    self.peak_cars = cars
                    self.set_mode("recover", step)
            else:  # self.mode == "recover"
                if cars <= self.trough_cars - DROP_TRIGGER:
                    # another fall of 300 below the lowest count restarts the 1,500 ticks
                    self.trough_cars = cars
                    self.peak_cars = cars
                    self.mode_since = step
                else:
                    if cars < self.trough_cars:
                        self.trough_cars = cars
                    if (
                        (cars >= self.trough_cars + RISE_CANCEL or step - self.mode_since >= RECOVER_TICKS)
                        and step - self.mode_since >= HOLD_TICKS
                    ):
                        self.peak_cars = cars
                        self.trough_cars = cars
                        self.set_mode("normal", step)

        # repair loop: resend while configs differ from the row, every 2.5 s at most
        # a knob missing from the reading counts as matched once the row went out,
        # so a knob CrowdNav never reports does not make us resend all run
        if self.sent and all(number(configs.get(k)) is None or same_value(configs.get(k), self.target[k])
                             for k in ROUTER_KNOBS):
            return False
        if time.time() - self.last_send < RESEND_PAUSE:
            return False
        return True

    def plan(self):
        configs = self.knowledge.monitored_data["configs"][-1]
        cc = number(configs.get("total_car_counter"))
        if cc is None or cc <= 0:
            return False
        command = dict(self.target)
        command["total_car_counter"] = configs.get("total_car_counter")
        self.knowledge.plan_data = command
        self.last_send = time.time()
        self.sent = True
        return True
