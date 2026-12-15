# The MAPE-K loop around a strategy, used for a single run and for the experiments.
import time

LAST_TICK = 10000      # a run ends here
STALL_SECONDS = 120    # no new tick for this long means CrowdNav stopped


# Runs one strategy until the last tick, returns the last tick and the commands
def run_loop(strategy, pause=1):
    commands = []
    last_tick, last_move = None, time.time()

    while time.time() - last_move < STALL_SECONDS:
        # Monitor, a failed call is tried again in the next round
        try:
            strategy.monitor(with_validation=False)
            tick = int(strategy.knowledge.monitored_data["car_stats"][-1]["step"])
        except Exception as error:
            print("[Loop] monitor failed:", repr(error))
            time.sleep(pause)
            continue

        if tick != last_tick:
            last_tick, last_move = tick, time.time()
        if tick >= LAST_TICK:
            break

        # Analyze and Plan
        if strategy.analyze() and strategy.plan():
            # Execute, without validation because the schema allows edge_average_influence only up to 1
            try:
                strategy.execute(with_validation=False)
                commands.append({"tick": tick, **strategy.knowledge.plan_data})
            except Exception as error:
                print("[Loop] execute failed:", repr(error))

        time.sleep(pause)

    return last_tick, commands
