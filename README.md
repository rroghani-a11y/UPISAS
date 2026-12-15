# A Situation Table for CrowdNav

This branch holds the code and data of our second report. CrowdNav simulates traffic in a town where some cars ask a navigation service for their route. Our strategy, built on the course framework [UPISAS](https://github.com/S2-group/UPISAS), sets the parameters of that service while the simulation runs.

## The strategy

The table keeps one router configuration for each of three traffic levels. Once per second the strategy reads the number of cars, picks the row and sends it when CrowdNav runs something else.

| traffic level | cars | freshness_cut_off_value | edge_average_influence | max_speed_and_length_factor | re_route_every_ticks | route_random_sigma |
| --- | --- | --- | --- | --- | --- | --- |
| light | up to 500 | 2000 | 200 | 1.27 | 29 | 0.21 |
| middle | 501 to 949 | 1800 | 97 | 1.26 | 31 | 0.24 |
| heavy | from 950 | 4520 | 375 | 1.03 | 13 | 0.21 |

## Where to find what

| Path | Contents |
| --- | --- |
| `UPISAS/strategies/table_strategy.py` | our strategy |
| `UPISAS/strategies/step_strategy.py`, `reactive_strategy.py`, `no_adaptation.py` | what we compare it with |
| `UPISAS/adaptation_loop.py` | the MAPE-K loop, the same for every strategy |
| `selection/` | the two regressions that proposed rows, with their training runs |
| `run_crowdnav.py` | runs our strategy once |
| `evaluation/experiments.py` | the five experiments of the report |
| `evaluation/RunnerConfig_crowdnav.py` | the Experiment Runner configuration |
| `evaluation/scenario_player.py` | starts CrowdNav with a scenario |
| `evaluation/scenarios/` | four sets of 40 scenarios |
| `evaluation/results/` | one row per run in `data/`, the scripts for the numbers and the figures |

## Recompute the numbers and figures

This needs only Python and matplotlib, without CrowdNav:

```sh
cd evaluation/results
python analysis.py
python figures.py
```

The first writes `numbers.md`, and the second writes three PDF files into `figures/`.

## How the rows were found

The rows were found before the evaluation. Two quadratic ridge regressions proposed configurations. Both predict median trip overhead from a row's five parameters. New simulation runs compared the proposals and decided which to keep. Those runs are not part of this branch, and the report gives the results of the tests that followed.

`selection/propose_heavy.py` trains on 336 runs and gives four proposals, including the heavy row. `selection/propose_middle.py` trains on 444 earlier runs and gives two proposals. The middle row lies halfway between the second and the configuration used before. No model produced the light row.

The training runs are in `selection/data/`. The scripts need only `numpy`, not CrowdNav. Run them with:

```sh
python selection/propose_heavy.py
python selection/propose_middle.py
```

## Run the strategy once

With Python 3.9 or newer, install the packages:

```sh
pip install -r requirements.txt
```

You also need CrowdNav from [JeremyGDiamond/Crowdnav-FAS2024](https://github.com/JeremyGDiamond/Crowdnav-FAS2024) running with its HTTP interface on port 8080. Restart the simulation and start the strategy right after it:

```sh
docker restart crowdnav
python run_crowdnav.py
```

Tests of the strategy run without CrowdNav:

```sh
python -m unittest UPISAS.tests.crowdnav.test_table_strategy
```

## Run an experiment

With CrowdNav's Kafka and HTTP containers running, initialise Experiment Runner and start a small version:

```sh
git submodule update --init
pip install -r experiment-runner/requirements.txt
EXPERIMENT=default_start SCENARIOS=main_014 REPETITIONS=1 python experiment-runner/experiment-runner/ evaluation/RunnerConfig_crowdnav.py
```

This uses one scenario and one run per strategy, taking about half an hour. Without `SCENARIOS` and `REPETITIONS`, the whole experiment runs and takes days on one computer. `EXPERIMENT` can be `default_start`, `mistuned_start`, `second_server`, `middle_row` or `switching_test`. CrowdNav has no scenario player, so `evaluation/scenario_player.py` starts it with a scenario, and no file of CrowdNav is changed. Results go to `evaluation/experiments/`.

## How this code relates to the reported runs

The reported runs were made on rented servers with longer versions of these files, which also managed several simulations at once and wrote more logs. For this branch we shortened them. We replayed the stored readings of 1,679 of the reported runs through the strategies here, and they sent the same commands as in those runs. We also made eight new runs with this code. The three without adaptation matched their stored results exactly, while the others came close. They cannot match exactly because a command arrives at a slightly different tick in every run. The switching test of the report ran without Experiment Runner.

## Reading the data

The files in `data/` have one row per run. Only the two `example_runs` files are different, they hold the readings and commands behind the figure with two scenarios. `median`, `mean` and `p90` are the median, mean and 90th percentile of the trip overhead. `ours` is the table strategy, while `light_only`, `middle_only` and `heavy_only` keep one row for the whole run. A run with status `error` means the simulation stopped, and it was repeated once (column `attempt`). `ours_variant` in `middle_row.csv` and `reactive` in `switching_test.csv` are not used in the report.

The folder covers the five experiments. Some smaller tests of the report have no data here. These are the comparisons of single rows before the evaluation, the repair test, the test in very heavy traffic, the attempts with other mechanisms and the split by the start of a trip.
