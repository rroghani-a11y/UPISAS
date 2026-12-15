# CrowdNav, reached through its HTTP interface.
import time

import requests

from UPISAS.exemplar import Exemplar

LAST_TICK = 10000    # a run ends here
MAX_WAIT = 120       # seconds


class CrowdNav(Exemplar):

    def __init__(self, base_endpoint="http://localhost:8080"):
        # No super().__init__(), it would create a container and CrowdNav has its own
        self.base_endpoint = base_endpoint
        self.exemplar_container = None

    # Wait until a new run is going, the monitor first still shows the old one
    def start_run(self):
        last_tick = None
        started = time.time()
        while time.time() - started < MAX_WAIT:
            tick = self.read_tick()
            if tick is not None:
                if last_tick is not None and last_tick < tick < LAST_TICK:
                    return True
                last_tick = tick
            time.sleep(0.5)
        print("[CrowdNav] no new run seen after", MAX_WAIT, "s")
        return False

    # Tick of the newest reading, None when there is no reading yet
    def read_tick(self):
        try:
            data = requests.get(self.base_endpoint + "/monitor", timeout=10).json()
            return data["car_stats"]["step"]
        except (requests.RequestException, ValueError, KeyError, TypeError):
            return None
