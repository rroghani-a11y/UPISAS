import time

import requests

from UPISAS.exemplar import Exemplar

LAST_STEP = 10000     # a run we follow must start below this step
MAX_WAIT = 120        # seconds, after that we stop waiting and let the loop decide


# CrowdNav, reached through its HTTP API.
# The three CrowdNav containers are started with docker compose,
# so this class does not create or start any container.
class CrowdNav(Exemplar):
    def __init__(self):
        # no super().__init__() here, because that would create a new container
        self.base_endpoint = "http://localhost:8080"
        self.exemplar_container = None

    # Wait until the simulation publishes data of a running run.
    # Right after "docker restart crowdnav" the API still shows the last
    # message of the old run. So we wait until the step number goes up,
    # and it has to be below 10,000, otherwise it is still the old run.
    def start_run(self):
        last_step = None
        started = time.time()
        while time.time() - started < MAX_WAIT:
            try:
                data = requests.get(self.base_endpoint + "/monitor/", timeout=10).json()
                step = data["car_stats"]["step"]
            except Exception:
                # API not up yet, or no data yet (null)
                step = None
            if step is not None:
                if last_step is not None and last_step < step < LAST_STEP:
                    return
                last_step = step
            time.sleep(1)
        print("[CrowdNav] no new run seen after", MAX_WAIT, "s, starting anyway")
