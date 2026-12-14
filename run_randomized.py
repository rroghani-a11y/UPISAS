
import time

from UPISAS.exemplars.crowdnav import CrowdNav

from UPISAS.strategies.cc2_randomized import (
    RandomizedPerformanceAwareStrategy,
)


LAST_STEP = 10000

PAUSE_SECONDS = 1

STALL_SECONDS = 120


if __name__ == "__main__":

    exemplar = CrowdNav()

    exemplar.start_run()

    strategy = RandomizedPerformanceAwareStrategy(
        exemplar,
        seed=42,
        max_trials=100,
    )

    last_seen_step = None

    last_move = time.time()

    while True:

        # Stop if CrowdNav is no longer progressing.
        if time.time() - last_move > STALL_SECONDS:

            print(
                "[RUNNER] No progress for",
                STALL_SECONDS,
                "seconds. Stopping."
            )

            break

        strategy.monitor(
            with_validation=False
        )

        data = strategy.knowledge.monitored_data

        if (
            "car_stats" not in data
            or not data["car_stats"]
            or not isinstance(data["car_stats"][-1], dict)
        ):

            time.sleep(PAUSE_SECONDS)

            continue

        car_stats = data["car_stats"][-1]

        step = car_stats.get("step") or 0

        overhead = car_stats.get(
            "total_trip_overhead_average"
        )

        print(
            "[RUNNER] Step:",
            step,
            "| Average trip overhead:",
            overhead,
        )

        if step != last_seen_step:

            last_seen_step = step

            last_move = time.time()

        if step >= LAST_STEP:

            print("[RUNNER] Simulation completed.")

            break

        should_adapt = strategy.analyze()

        if should_adapt:
            if strategy.plan():
                strategy.execute(
                    with_validation=False
                )

        time.sleep(PAUSE_SECONDS)

    print("\n========== FINAL RESULTS ==========")

    print(
        "Number of trials:",
        strategy.trial_number,
    )

    print(
        "Adaptation commands:",
        strategy.adaptation_count,
    )

    print(
        "Best configuration:",
        strategy.best_config,
    )

    print(
        "Best measured overhead:",
        strategy.best_overhead,
    )
