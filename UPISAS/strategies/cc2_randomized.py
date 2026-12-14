import math
import random
import statistics
import time
import requests

from UPISAS.strategy import Strategy
import UPISAS
import UPISAS.strategy as base_strategy


# Settings
REQUEST_TIMEOUT = 10
MIN_STEP = 20
WARMUP_STEPS = 100
EVALUATION_STEPS = 300
RESEND_PAUSE = 2.5
MAX_TRIALS = 100

# CrowdNav configuration parameters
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

# Parameters changed by the strategy
OPTIMIZED_KNOBS = [
    "freshness_cut_off_value",
    "edge_average_influence",
    "max_speed_and_length_factor",
    "re_route_every_ticks",
    "route_random_sigma",
]

# Search limits for each parameter
PARAMETER_BOUNDS = {
    "freshness_cut_off_value": (1000.0, 5000.0),
    "edge_average_influence": (50.0, 400.0),
    "max_speed_and_length_factor": (1.0, 1.4),
    "re_route_every_ticks": (10.0, 40.0),
    "route_random_sigma": (0.10, 0.40),
}

DISTANCE_PENALTY = 0.002
ADAPTATION_PENALTY = 0.001


# Add a timeout to UPISAS HTTP requests
class TimeoutRequests:
    exceptions = requests.exceptions

    @staticmethod
    def get(*args, **kwargs):
        kwargs.setdefault("timeout", REQUEST_TIMEOUT)
        return requests.get(*args, **kwargs)

    @staticmethod
    def put(*args, **kwargs):
        kwargs.setdefault("timeout", REQUEST_TIMEOUT)
        return requests.put(*args, **kwargs)


UPISAS.requests = TimeoutRequests
base_strategy.requests = TimeoutRequests


# Helper functions
def to_number(value):
    try:
        value = float(value)
        if math.isfinite(value):
            return value
    except (TypeError, ValueError):
        pass
    return None


def same_value(a, b):
    a = to_number(a)
    b = to_number(b)
    return a is not None and b is not None and abs(a - b) < 1e-9


def configurations_equal(actual, target):
    for knob in ROUTER_KNOBS:
        if not same_value(actual.get(knob), target[knob]):
            return False
    return True


def normalized_distance(config_a, config_b):
    total = 0

    for knob in OPTIMIZED_KNOBS:
        low, high = PARAMETER_BOUNDS[knob]
        difference = abs(float(config_a[knob]) - float(config_b[knob]))
        total += difference / (high - low)

    return total / len(OPTIMIZED_KNOBS)


def generate_candidate(current_config, rng):
    """Change one randomly selected parameter by a small amount."""
    for _ in range(20):
        knob = rng.choice(OPTIMIZED_KNOBS)
        low, high = PARAMETER_BOUNDS[knob]

        current = float(current_config[knob])
        max_change = (high - low) * 0.10
        new_value = current + rng.uniform(-max_change, max_change)

        # Keep the new value inside its allowed range.
        new_value = max(low, min(high, new_value))

        if knob == "re_route_every_ticks":
            new_value = int(round(new_value))

        if not same_value(current, new_value):
            candidate = dict(current_config)
            candidate[knob] = new_value
            return candidate

    return None


def get_trip_count(stats):
    """Return a completed-trip counter if CrowdNav provides one."""
    names = [
        "total_trip_count",
        "total_trips",
        "completed_trips",
        "trips_completed",
        "trip_count",
    ]

    for name in names:
        count = to_number(stats.get(name))
        if count is not None and count >= 0:
            return count

    return None


class RandomizedPerformanceAwareStrategy(Strategy):

    def __init__(self, exemplar, seed=None, max_trials=MAX_TRIALS):
        super().__init__(exemplar)
        self.rng = random.Random(seed)
        self.max_trials = max_trials
        self.reset()

    def reset(self):
        self.best_config = None
        self.best_overhead = None
        self.target = None

        self.phase = "baseline"
        self.phase_start = None
        self.last_sample_step = None
        self.samples = []

        self.previous_trip_count = None
        self.previous_average = None

        self.trial_number = 0
        self.adaptation_count = 0
        self.last_send = 0
        self.last_step = None

    def monitor(self, endpoint_suffix="monitor",
                with_validation=False, verbose=False):
        try:
            return super().monitor(
                endpoint_suffix,
                with_validation=False,
                verbose=verbose,
            )
        except Exception as error:
            print("[RANDOM] Monitor failed:", error)
            return False

    def execute(self, adaptation=None, endpoint_suffix="execute",
                with_validation=False):
        try:
            return super().execute(
                adaptation,
                endpoint_suffix,
                with_validation=False,
            )
        except Exception as error:
            print("[RANDOM] Execute failed:", error)
            return False

    def valid_configuration(self, configs):
        if not isinstance(configs, dict):
            return False

        for knob in ROUTER_KNOBS:
            if to_number(configs.get(knob)) is None:
                return False

        return True

    def collect_sample(self, stats):
        average = to_number(stats.get("total_trip_overhead_average"))
        if average is None:
            return

        trip_count = get_trip_count(stats)

        if trip_count is None:
            # Fallback: use the cumulative average supplied by CrowdNav.
            self.samples.append(average)
            return

        if self.previous_trip_count is not None:
            new_trips = trip_count - self.previous_trip_count

            if new_trips > 0:
                old_total = self.previous_average * self.previous_trip_count
                new_total = average * trip_count
                window_average = (new_total - old_total) / new_trips

                if math.isfinite(window_average):
                    self.samples.append(window_average)

        self.previous_trip_count = trip_count
        self.previous_average = average

    def calculate_score(self, overhead, config):
        distance = normalized_distance(config, self.best_config)
        return (
            overhead
            + DISTANCE_PENALTY * distance
            + ADAPTATION_PENALTY
        )

    def start_trial(self):
        if self.trial_number >= self.max_trials:
            print("[RANDOM] Maximum number of trials reached.")
            return False

        candidate = generate_candidate(self.best_config, self.rng)
        if candidate is None:
            print("[RANDOM] Could not create a new candidate.")
            return False

        self.trial_number += 1
        self.target = candidate
        self.phase = "trial"
        self.phase_start = None
        self.last_sample_step = None
        self.samples = []
        self.previous_trip_count = None
        self.previous_average = None

        changed = []
        for knob in OPTIMIZED_KNOBS:
            if not same_value(candidate[knob], self.best_config[knob]):
                changed.append(knob)

        print("[RANDOM] Trial", self.trial_number, "changing:", changed)
        print("[RANDOM] Candidate:", candidate)
        return True

    def finish_evaluation(self):
        if not self.samples:
            print("[RANDOM] No performance samples were collected.")

            if self.phase == "baseline":
                self.best_overhead = float("inf")
                return self.start_trial()

            self.target = dict(self.best_config)
            self.phase = "rollback"
            self.phase_start = None
            return True

        overhead = statistics.median(self.samples)
        print("[RANDOM] Phase:", self.phase, "overhead:", round(overhead, 6))

        if self.phase == "baseline":
            self.best_overhead = overhead
            print("[RANDOM] Initial baseline:", round(overhead, 6))
            return self.start_trial()

        if self.phase == "trial":
            candidate_score = self.calculate_score(overhead, self.target)
            best_score = self.best_overhead

            print("[RANDOM] Candidate score:", round(candidate_score, 6))
            print("[RANDOM] Best overhead:", round(best_score, 6))

            if candidate_score < best_score:
                print("[RANDOM] Candidate accepted.")
                self.best_config = dict(self.target)
                self.best_overhead = overhead
                return self.start_trial()

            print("[RANDOM] Candidate rejected. Restoring best configuration.")
            self.target = dict(self.best_config)
            self.phase = "rollback"
            self.phase_start = None
            self.samples = []
            return True

        return False

    def analyze(self):
        try:
            stats = self.knowledge.monitored_data["car_stats"][-1]
            configs = self.knowledge.monitored_data["configs"][-1]
            step = to_number(stats.get("step"))
        except (KeyError, IndexError, TypeError):
            return False

        if step is None:
            return False

        # A lower step number means a new simulation run has started.
        if self.last_step is not None and step < self.last_step:
            print("[RANDOM] New simulation run.")
            self.reset()

        self.last_step = step

        if step < MIN_STEP or not self.valid_configuration(configs):
            return False

        # Save the starting configuration.
        if self.best_config is None:
            self.best_config = {
                knob: configs[knob] for knob in ROUTER_KNOBS
            }
            self.target = dict(self.best_config)
            self.phase = "baseline"
            print("[RANDOM] Starting configuration:", self.best_config)

        # Wait until CrowdNav has applied the requested configuration.
        if not configurations_equal(configs, self.target):
            if time.time() - self.last_send >= RESEND_PAUSE:
                print("[RANDOM] Sending configuration update.")
                return True
            return False

        # Start measuring after the configuration has been applied.
        if self.phase_start is None:
            self.phase_start = step
            self.last_sample_step = None
            self.samples = []
            self.previous_trip_count = None
            self.previous_average = None

            if self.phase == "rollback":
                print("[RANDOM] Previous configuration restored.")
                return self.start_trial()

            print("[RANDOM] Evaluation started at step", step)
            return False

        elapsed = step - self.phase_start

        # Give CrowdNav time to settle before measuring.
        if elapsed <= WARMUP_STEPS:
            return False

        if step != self.last_sample_step:
            self.collect_sample(stats)
            self.last_sample_step = step

        if elapsed >= WARMUP_STEPS + EVALUATION_STEPS:
            return self.finish_evaluation()

        return False

    def plan(self):
        try:
            configs = self.knowledge.monitored_data["configs"][-1]
        except (KeyError, IndexError):
            return False

        if not self.valid_configuration(configs) or self.target is None:
            return False

        # Copy the target router settings.
        command = dict(self.target)

        # Keep the scenario's current car count.
        car_count = to_number(configs.get("total_car_counter"))
        if car_count is None or car_count <= 0:
            return False

        command["total_car_counter"] = configs["total_car_counter"]

        self.knowledge.plan_data = command
        self.last_send = time.time()
        self.adaptation_count += 1

        print("[RANDOM] Sending adaptation:", command)
        return True
