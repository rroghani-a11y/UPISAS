# Baseline: the step strategy of RTX (Schmid et al., SEAMS 2017, Listing 4).
# It tries each exploration value, measures its mean trip overhead and keeps the best one.
from UPISAS.strategy import Strategy

# Settings, the trip numbers are one tenth of the paper's so the sweep fits into 10,000 ticks
VALUES = [0.0, 0.1, 0.2]    # exploration_percentage
IGNORE_TRIPS = 100          # trips to skip after a change
SAMPLE_TRIPS = 500          # trips to measure per value


# Sum of all trip overheads so far, CrowdNav computes its mean as sum / (trips + 1)
def overhead_sum(stats):
    return stats["total_trip_overhead_average"] * (stats["total_trips"] + 1)


# Mean overhead of the trips that finished between two readings
def mean_between(earlier, later):
    new_trips = later["total_trips"] - earlier["total_trips"]
    return (overhead_sum(later) - overhead_sum(earlier)) / new_trips


class StepStrategy(Strategy):

    def __init__(self, exemplar):
        super().__init__(exemplar)
        self.phase = "send"         # send, check, ignore, sample or done
        self.value = VALUES[0]      # the value we are on
        self.means = {}             # value -> measured mean overhead
        self.trips_at_send = None
        self.sample_start = None    # reading at the start of the sample

    def analyze(self):
        stats = self.knowledge.monitored_data["car_stats"][-1]
        configs = self.knowledge.monitored_data["configs"][-1]

        # A command can get lost, so check that CrowdNav runs our value
        if self.phase == "check":
            if abs(configs["exploration_percentage"] - self.value) > 1e-9:
                self.phase = "send"
            elif len(self.means) == len(VALUES):
                self.phase = "done"
            else:
                self.phase = "ignore"

        # Skip the first trips after the change, then measure
        if self.phase == "ignore":
            if stats["total_trips"] >= self.trips_at_send + IGNORE_TRIPS:
                self.sample_start = stats
                self.phase = "sample"
        elif self.phase == "sample":
            if stats["total_trips"] >= self.sample_start["total_trips"] + SAMPLE_TRIPS:
                self.means[self.value] = mean_between(self.sample_start, stats)
                self.next_value()

        return self.phase == "send"

    def next_value(self):
        if len(self.means) < len(VALUES):
            self.value = VALUES[len(self.means)]
        else:
            # Our addition to RTX: go back to the best value and keep it
            self.value = min(self.means, key=self.means.get)
            print(f"[Step] means {self.means}, keeping {self.value}")
        self.phase = "send"

    def plan(self):
        configs = self.knowledge.monitored_data["configs"][-1]
        stats = self.knowledge.monitored_data["car_stats"][-1]
        self.knowledge.plan_data = {**configs, "exploration_percentage": self.value}
        self.trips_at_send = stats["total_trips"]
        self.phase = "check"
        return True
