# Checks the table strategy with made-up readings, no CrowdNav needed.
import unittest

from UPISAS.strategies.table_strategy import TABLE, TableStrategy, level_of

START = {
    "exploration_percentage": 0.5,
    "re_route_every_ticks": 600,
    "route_random_sigma": 0.2,
    "average_edge_duration_factor": 1,
    "max_speed_and_length_factor": 1,
    "freshness_cut_off_value": 90,
    "freshness_update_factor": 10,
    "edge_average_influence": 140,
}


class TestTableStrategy(unittest.TestCase):

    def setUp(self):
        self.strategy = TableStrategy(exemplar=None)
        self.strategy.knowledge.monitored_data = {"car_stats": [], "configs": []}
        self.running = dict(START)    # what CrowdNav runs

    # One round of the loop, returns the command or None
    def round(self, tick, cars):
        self.strategy.knowledge.monitored_data["car_stats"].append({"step": tick})
        self.strategy.knowledge.monitored_data["configs"].append({**self.running, "total_car_counter": cars})
        if not self.strategy.analyze():
            return None
        self.strategy.plan()
        command = dict(self.strategy.knowledge.plan_data)
        self.running = {knob: value for knob, value in command.items() if knob != "total_car_counter"}
        self.strategy.last_send = 0    # no waiting in a test
        return command

    def test_levels(self):
        self.assertEqual([level_of(cars) for cars in (500, 501, 949, 950)], ["light", "middle", "middle", "heavy"])

    def test_first_command_has_all_nine_values(self):
        command = self.round(30, 750)
        self.assertEqual(set(command), set(START) | {"total_car_counter"})
        self.assertEqual(command["re_route_every_ticks"], TABLE["middle"]["re_route_every_ticks"])
        self.assertEqual(command["exploration_percentage"], 0)
        self.assertEqual(command["total_car_counter"], 750)

    def test_no_command_at_the_very_start(self):
        self.assertIsNone(self.round(10, 750))

    def test_nothing_to_do_when_the_row_runs(self):
        self.round(30, 750)
        self.assertIsNone(self.round(60, 750))

    def test_level_changes_wait_300_ticks(self):
        self.round(30, 750)
        self.assertIsNone(self.round(200, 1000))
        command = self.round(330, 1000)
        self.assertEqual(command["re_route_every_ticks"], TABLE["heavy"]["re_route_every_ticks"])

    def test_repair_after_a_reset(self):
        self.round(30, 750)
        self.running = dict(START)
        command = self.round(60, 750)
        self.assertEqual(command["freshness_cut_off_value"], TABLE["middle"]["freshness_cut_off_value"])


if __name__ == "__main__":
    unittest.main()
