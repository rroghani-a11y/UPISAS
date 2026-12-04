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

# the eight router knobs, the ninth knob total_car_counter belongs to the scenario
ROUTER_KNOBS = ["exploration_percentage", "re_route_every_ticks", "route_random_sigma",
                "average_edge_duration_factor", "max_speed_and_length_factor",
                "freshness_cut_off_value", "freshness_update_factor", "edge_average_influence"]
BANDS = ["light", "middle", "heavy"]
ROW_KNOBS = ["freshness_cut_off_value", "edge_average_influence", "max_speed_and_length_factor",
             "re_route_every_ticks", "route_random_sigma"]

MIN_STEP = 20         # a command sent before CrowdNav's first command poll (tick 10) gets lost
RESEND_PAUSE = 2.5    # seconds, a command needs about 1 s to show up in configs

# the table: one row of router knob values per car band, chosen in our local test runs. no hysteresis
# a row change needs hold_ticks since the last one, so a car count that swings across a limit cannot flip the row
# TABLE START
# light: 500 cars or fewer, middle: 501 to 949 cars, heavy: 950 cars or more
# each row holds the values chosen for its band in our local test runs
TABLE = {
    "rows": {
        "light": {"freshness_cut_off_value": 2000, "edge_average_influence": 200, "max_speed_and_length_factor": 1.27, "re_route_every_ticks": 29, "route_random_sigma": 0.21},
        "middle": {"freshness_cut_off_value": 1800, "edge_average_influence": 97, "max_speed_and_length_factor": 1.26, "re_route_every_ticks": 31, "route_random_sigma": 0.24},
        "heavy": {"freshness_cut_off_value": 4520, "edge_average_influence": 375, "max_speed_and_length_factor": 1.03, "re_route_every_ticks": 13, "route_random_sigma": 0.21},
    },
    "bands": {"light_upto": 500, "heavy_from": 950, "hold_ticks": 300},
}
# TABLE END


def number(x):
    # a float, or None when it is missing or not a number (nan and inf count as missing)
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def same_value(a, b):
    # configs come back as floats after a command (29 -> 29.0), so compare as numbers
    a, b = number(a), number(b)
    return a is not None and b is not None and abs(a - b) < 1e-9


def check_table(t):
    # stop at the start if the table is broken, never in the middle of a run
    for band in BANDS:
        row = t["rows"][band]
        if sorted(row) != sorted(ROW_KNOBS):
            raise ValueError("row %s must have exactly the five row knobs" % band)
        for k, v in row.items():
            if number(v) is None:
                raise ValueError("row %s: %s is not a number" % (band, k))
    b = t["bands"]
    if not (number(b["light_upto"]) is not None and number(b["heavy_from"]) is not None
            and b["light_upto"] < b["heavy_from"] and number(b["hold_ticks"]) is not None):
        raise ValueError("band limits must be numbers with light_upto < heavy_from")
    return t


def band_of(cars, b):
    # light up to light_upto, heavy from heavy_from, middle between
    if cars >= b["heavy_from"]:
        return "heavy"
    if cars <= b["light_upto"]:
        return "light"
    return "middle"


class CC2Strategy(Strategy):
    def __init__(self, exemplar, table=None):
        super().__init__(exemplar)
        self.t = check_table(table if table is not None else TABLE)
        self.reset()

    def reset(self):
        self.start_knobs = None   # the eight router knobs of the first usable reading
        self.band = None          # car band in force
        self.band_since = None    # step of the last band change
        self.target = None        # the eight router knobs we want now
        self.last_send = 0.0      # time of our last command
        self.last_step = None     # to notice a new run

    # monitor without the schema check, and a failed call does not stop the loop
    def monitor(self, endpoint_suffix="monitor", with_validation=False, verbose=False):
        try:
            return super().monitor(endpoint_suffix, with_validation=False, verbose=verbose)
        except Exception as e:
            print("[CC2] monitor failed, trying again next round:", repr(e))
            return False

    # same for execute, a lost command is caught later because configs stay different
    def execute(self, adaptation=None, endpoint_suffix="execute", with_validation=False):
        try:
            return super().execute(adaptation, endpoint_suffix, with_validation=False)
        except Exception as e:
            print("[CC2] execute failed, trying again later:", repr(e))
            return False

    def set_target(self):
        # start knobs with the row of the band on top
        new = dict(self.start_knobs)
        new.update(self.t["rows"][self.band])
        new["exploration_percentage"] = 0.0   # do not keep a bad start value
        new["re_route_every_ticks"] = int(round(float(new["re_route_every_ticks"])))
        self.target = new

    def analyze(self):
        try:
            stats = self.knowledge.monitored_data["car_stats"][-1]
            configs = self.knowledge.monitored_data["configs"][-1]
            step = number(stats["step"])
        except (KeyError, IndexError, TypeError):
            return False   # no usable reading yet
        if not isinstance(configs, dict) or step is None:
            return False

        # the step went down, so CrowdNav started a new run: start over
        if self.last_step is not None and step < self.last_step:
            print("[CC2] new run at step", step)
            self.reset()
        self.last_step = step

        if step < MIN_STEP:
            return False

        cars = number(configs.get("total_car_counter"))
        if cars is not None and cars <= 0:
            cars = None   # a count of 0 or less is junk, never pick a band from it
        b = self.t["bands"]
        if self.target is None:
            # first usable reading: keep its router knobs, take the row of its car band
            if any(number(configs.get(k)) is None for k in ROUTER_KNOBS) or cars is None:
                return False   # a knob is missing or junk in this reading, wait for the next one
            self.start_knobs = {k: configs[k] for k in ROUTER_KNOBS}
            self.band, self.band_since = band_of(cars, b), step
            self.set_target()
            print("[CC2] step", step, "cars", cars, "sending row", self.band)
            return True

        # car band: change when the count is in another band and the last change is older than the hold
        if cars is not None:
            new = band_of(cars, b)
            if new != self.band and step - self.band_since >= b["hold_ticks"]:
                print("[CC2] step", step, "cars", cars, "band", self.band, "->", new)
                self.band, self.band_since = new, step
                self.set_target()

        # does CrowdNav run with the target of our row?
        if all(same_value(configs.get(k), self.target[k]) for k in ROUTER_KNOBS):
            return False
        # different, but our last command may still be on its way
        if time.time() - self.last_send < RESEND_PAUSE:
            return False
        print("[CC2] step", step, "configs differ from row", self.band, ", sending it")
        return True

    def plan(self):
        configs = self.knowledge.monitored_data["configs"][-1]
        command = dict(self.target)
        # all nine knobs, the car count always copied from the newest reading (never ours)
        cc = number(configs.get("total_car_counter"))
        if cc is None or cc <= 0:
            return False   # without a usable car count we would send null or junk, so wait for a full reading
        command["total_car_counter"] = configs.get("total_car_counter")
        self.knowledge.plan_data = command
        self.last_send = time.time()
        return True
