import time

from UPISAS.exemplars.crowdnav import CrowdNav
from UPISAS.strategies.cc2_strategy import CC2Strategy

LAST_STEP = 10000      # one run is 10,000 simulation steps
PAUSE_SECONDS = 1      # time between two rounds of the loop
STALL_SECONDS = 120    # no new step for this long means CrowdNav stopped, so we stop too

if __name__ == "__main__":
    exemplar = CrowdNav()
    exemplar.start_run()

    strategy = CC2Strategy(exemplar)
    last_seen_step, last_move = None, time.time()

    while True:
        # without this the loop would wait forever if CrowdNav stops just before 10,000
        if time.time() - last_move > STALL_SECONDS:
            print("no new step for", STALL_SECONDS, "s, stopping")
            break

        # Monitor (our monitor() never raises, a failed call just keeps the older reading)
        strategy.monitor(with_validation=False)
        data = strategy.knowledge.monitored_data
        if "car_stats" not in data or not isinstance(data["car_stats"][-1], dict):
            # no usable reading yet
            time.sleep(PAUSE_SECONDS)
            continue

        car_stats = data["car_stats"][-1]
        step = car_stats.get("step") or 0
        print("step", step, "mean trip overhead", car_stats.get("total_trip_overhead_average"))
        if step != last_seen_step:
            last_seen_step, last_move = step, time.time()

        if step >= LAST_STEP:
            break

        # Analyze, Plan, Execute
        # validation is off because the schema allows edge_average_influence
        # only up to 1, while CrowdNav really runs with 140
        if strategy.analyze():
            if strategy.plan():
                strategy.execute(with_validation=False)

        time.sleep(PAUSE_SECONDS)
