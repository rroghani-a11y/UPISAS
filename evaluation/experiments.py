# The five experiments of the report: scenarios, strategies and start configuration.
from UPISAS.strategies.no_adaptation import NoAdaptation
from UPISAS.strategies.reactive_strategy import ReactiveStrategy
from UPISAS.strategies.step_strategy import StepStrategy
from UPISAS.strategies.table_strategy import TABLE, TableStrategy

# CrowdNav's default configuration
DEFAULT_START = {
    "exploration_percentage": 0.0,
    "re_route_every_ticks": 60,
    "route_random_sigma": 0.2,
    "average_edge_duration_factor": 1,
    "max_speed_and_length_factor": 1,
    "freshness_cut_off_value": 90,
    "freshness_update_factor": 10,
    "edge_average_influence": 140,
}

# The bad start that the step strategy can repair
MISTUNED_START = {**DEFAULT_START, "exploration_percentage": 0.5, "re_route_every_ticks": 600}


# Our strategy with the same row on every level, so one row is kept for the whole run
def only_row(level):
    return lambda exemplar: TableStrategy(exemplar, {name: TABLE[level] for name in TABLE})


STRATEGIES = {
    "ours": TableStrategy,
    "step": StepStrategy,
    "reactive": ReactiveStrategy,
    "none": NoAdaptation,
    "light_only": only_row("light"),
    "middle_only": only_row("middle"),
    "heavy_only": only_row("heavy"),
}

# Each strategy has a first seed, a run uses first seed + 100 * repetition + scenario number
EXPERIMENTS = {
    "default_start": {
        "scenarios": "main",
        "start": DEFAULT_START,
        "repetitions": 5,
        "seeds": {"ours": 83000, "step": 86000, "reactive": 84000, "none": 85000},
    },
    "mistuned_start": {
        "scenarios": "main",
        "start": MISTUNED_START,
        "repetitions": 5,
        "seeds": {"ours": 88000, "step": 91000, "reactive": 89000, "none": 90000},
    },
    "second_server": {
        "scenarios": "second_server",
        "start": DEFAULT_START,
        "repetitions": 5,
        "seeds": {"ours": 64000, "reactive": 65000, "none": 66000},
    },
    "middle_row": {
        "scenarios": "middle_row",
        "start": DEFAULT_START,
        "repetitions": 4,
        "seeds": {"ours": 161000, "middle_only": 162000, "reactive": 164000, "none": 165000},
    },
    # The runs of the report's switching test were made without Experiment Runner
    "switching_test": {
        "scenarios": "switching_test",
        "start": DEFAULT_START,
        "repetitions": 3,
        "seeds": {"ours": 81000, "middle_only": 81300, "light_only": 81600, "heavy_only": 81900},
    },
}
