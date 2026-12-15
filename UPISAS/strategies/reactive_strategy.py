# Baseline: the reactive strategy from the course material.
# It re-routes more often when the trip overhead rises above its normal level.
from UPISAS.strategy import Strategy

# Settings
MIN_TRIPS = 50        # trips per window
LEARN_WINDOWS = 4     # windows used to learn the normal overhead
TOLERANCE = 1.2       # react when the overhead is 20% above normal

NORMAL = {"re_route_every_ticks": 30, "freshness_cut_off_value": 300}
REACTIVE = {"re_route_every_ticks": 10, "freshness_cut_off_value": 500}


# Mean overhead of the trips that finished between two readings
def window_overhead(earlier, later):
    trips = later["total_trips"] - earlier["total_trips"]
    # The monitor gives the mean over the whole run, so turn it back into sums
    sum_later = later["total_trip_overhead_average"] * (later["total_trips"] + 1)
    sum_earlier = earlier["total_trip_overhead_average"] * (earlier["total_trips"] + 1)
    return (sum_later - sum_earlier) / trips


class ReactiveStrategy(Strategy):

    def __init__(self, exemplar):
        super().__init__(exemplar)
        self.mode = None            # normal or reactive
        self.window_start = None    # reading at the start of the window
        self.learned = []           # overheads of the first windows
        self.normal = None          # normal overhead level

    def analyze(self):
        stats = self.knowledge.monitored_data["car_stats"][-1]

        # First round: send the normal configuration
        if self.mode is None:
            self.mode = "normal"
            return True

        # Wait until the window has enough trips
        if self.window_start is None:
            self.window_start = stats
            return False
        if stats["total_trips"] - self.window_start["total_trips"] < MIN_TRIPS:
            return False

        overhead = window_overhead(self.window_start, stats)
        self.window_start = stats

        # Learn the normal overhead from the first windows
        if self.normal is None:
            self.learned.append(overhead)
            if len(self.learned) == LEARN_WINDOWS:
                self.normal = sum(self.learned) / LEARN_WINDOWS
            return False

        # Change the mode when the overhead crosses the limit
        wanted = "reactive" if overhead > TOLERANCE * self.normal else "normal"
        if wanted == self.mode:
            return False
        print(f"[Reactive] tick {stats['step']}: window overhead {overhead:.3f}, mode {wanted}")
        self.mode = wanted
        return True

    def plan(self):
        configs = self.knowledge.monitored_data["configs"][-1]
        changes = REACTIVE if self.mode == "reactive" else NORMAL
        self.knowledge.plan_data = {**configs, **changes}
        return True
