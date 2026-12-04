# UPISAS
Unified Python interface for self-adaptive system exemplars.

### Prerequisites 
Tested with Python 3.9.12, should work with >=3.7.

### Installation
In a terminal, navigate to the parent folder of the project and issue:
```
pip install -r requirements.txt
```
### Run unit tests
In a terminal, navigate to the parent folder of the project and issue:
```
python -m UPISAS.tests.upisas.test_exemplar
python -m UPISAS.tests.upisas.test_strategy
python -m UPISAS.tests.swim.test_swim_interface
```
### Run
In a terminal, navigate to the parent folder of the project and issue:
```
python run.py
```

### Using experiment runner 
**Please be advised**, experiment runner does not work on native Windows. Since UPISAS also uses docker, your Windows system should have the Windows Subsystem for Linux (WSL) installed already. You can then simply use Python within the WSL for both UPISAS and Experiment Runner (restart the installation above from scratch there, and then proceed with the below).
```
cd experiment-runner
git submodule update --init --recursive
pip install -r requirements.txt
cd ..
sh run.sh 
```



### CrowdNav baseline (RTX step strategy)
The baseline of our project is the step strategy of RTX (Schmid et al., SEAMS 2017, Listing 4).
It tries `exploration_percentage` 0.0, 0.1 and 0.2 one after the other, measures the mean trip overhead of each and then keeps the best one.
The strategy is in `UPISAS/strategies/crowdnav_rtx_step.py`. The experiment compares it with a run where nothing is adapted.

Start the CrowdNav containers (kafka, http-server, crowdnav) first, then from the parent folder of the project:
```
python experiment-runner/experiment-runner/ UPISAS/experiment_runner_configs/RunnerConfig_crowdnav_baseline.py
```
This does 10 runs of 10,000 steps (5 per treatment, about 45 minutes in total).
Every run starts from the values in CrowdNav's `knobs.json`. For our results that was `explorationPercentage` 0.5 and `reRouteEveryTicks` 600.
The results go to `UPISAS/experiment_runner_configs/experiments/crowdnav_rtx_step_baseline/`: a `run_table.csv` with one row per run and a folder per run with the monitor readings and the trips.

To use the sample sizes of the paper (ignore 1000 trips, sample 5000, 80,000 steps per run):
```
BASELINE_PAPER_SIZES=1 python experiment-runner/experiment-runner/ UPISAS/experiment_runner_configs/RunnerConfig_crowdnav_baseline.py
```
On macOS a run can crash at its first request. Setting `no_proxy='*'` before the command fixes that.


### Code Challenge 2 (CC2Strategy)

#### Files
- `UPISAS/strategies/cc2_strategy.py`: the strategy, class `CC2Strategy`
- `UPISAS/exemplars/crowdnav.py`: CrowdNav through its HTTP API at `http://localhost:8080`. It does not create or start any container.
- `run_challenge.py`: the MAPE loop. It stops at step 10,000.

#### What the strategy does
About once per second the loop reads `total_car_counter` under `configs` and picks the row for that car band:

| band | `freshness_cut_off_value` | `edge_average_influence` | `max_speed_and_length_factor` | `re_route_every_ticks` | `route_random_sigma` |
|---|---|---|---|---|---|
| 500 cars or fewer | 2000 | 200 | 1.27 | 29 | 0.21 |
| 501 to 949 cars | 1800 | 97 | 1.26 | 31 | 0.24 |
| 950 cars or more | 4520 | 375 | 1.03 | 13 | 0.21 |

`exploration_percentage` is always sent as 0.0, so a bad start value does not carry over. The two other router knobs the table does not set keep the values of the strategy's first usable reading of the run (step 20 or later). Every command holds all nine knobs, and `total_car_counter` is copied from the newest reading, so we never change it. A row change waits at least 300 ticks after the previous one. If `configs` differ from the row (a lost command or a changed knob), the row is sent again. If the step number drops, the strategy starts over. Every GET and PUT request has a 10 s timeout, so a server that stops answering cannot freeze the loop. A reading that fails is tried again in the next round, and a command that fails is sent again if `configs` still differ from the row.

#### How to run
Requirements are the same as for Code Challenge 1: Python 3.9 with `pip install -r requirements.txt`, and CrowdNav set up as in Code Challenge 1, Part 1, with CrowdNav's default `knobs.json` (exploration 0.0, re-routing 60). The strategy sends exploration 0.0 and keeps the two other router knobs it does not set at their start values.

In a terminal, restart CrowdNav and right away, from the repository root, start the loop:
```
docker restart crowdnav
python run_challenge.py
```

Restart CrowdNav first and start the script right after. The script joins the run that is going, and every tick before its first command runs on CrowdNav's default. If the script is started first, it waits at most 120 s for a new run. If CrowdNav is not restarted within that time and the monitor still shows a finished run past step 10,000, the script stops at once and sends nothing.

#### Our test runs
Most of our test runs used an earlier version of this table that had another row for 950 cars or more (1559, 147, 2.2, 29, 0.38). The light and middle rows and the limits were the same. With that earlier version, on 12 test scenarios of our own (5 runs per strategy), the mean over the runs of the whole-run median trip overhead was lower than the course baseline's in 9 of 12 scenarios, with an average difference of 0.031 over all 12. Over all 19 scenarios we ran with that version (3 to 16 runs per strategy and scenario, including the course's known test scenario), it was lower in 14 of 19, by about 0.024 on average.

In a separate set of 19 heavy-traffic scenarios of our own, different from the 19 above (5 runs per strategy), the table with the current heavy row was lower than the course baseline in 16 of 19 scenarios and the earlier version in 13 of 19, again by the mean over the runs of the whole-run median. On those scenarios the current heavy row gave a whole-run median about 0.02 lower than the earlier one on average, while the slowest trips got somewhat slower when roads were slowed. On 40 other heavy-traffic scenarios with three or four groups of junctions slowed early (2 runs per strategy), the current heavy row showed no gain in the whole-run median, and its mean and slowest trips were clearly worse. On 40 further scenarios of our own with light, middle and heavy traffic (5 runs per strategy), the current table was lower than the course baseline in 37 of 40, by about 0.03 on average. It was clearly lower in light and middle traffic and about level in heavy traffic with three or four groups of junctions slowed. The differences are small, and the hidden scenarios may behave differently.
