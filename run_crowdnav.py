# Runs the table strategy once on a CrowdNav that was just restarted.
from UPISAS.adaptation_loop import run_loop
from UPISAS.exemplars.crowdnav import CrowdNav
from UPISAS.strategies.table_strategy import TableStrategy

if __name__ == "__main__":
    exemplar = CrowdNav()
    if exemplar.start_run():
        strategy = TableStrategy(exemplar)
        last_tick, commands = run_loop(strategy)
        stats = strategy.knowledge.monitored_data["car_stats"][-1]
        print("last tick:", last_tick)
        print("commands sent:", len(commands))
        print("mean trip overhead:", stats["total_trip_overhead_average"])
