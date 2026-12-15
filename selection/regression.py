# Shared parts of the two regressions: reading runs, scaling configurations, quadratic terms.
import csv
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent

PARAMETERS = [
    "freshness_cut_off_value",
    "edge_average_influence",
    "max_speed_and_length_factor",
    "re_route_every_ticks",
    "route_random_sigma",
]
DECIMALS = [0, 0, 2, 0, 2]


# One row per run, the configuration and the median trip overhead it gave
def read_runs(name):
    with open(HERE / "data" / f"{name}.csv") as file:
        return list(csv.DictReader(file))


def configuration_of(run):
    return tuple(float(run[parameter]) for parameter in PARAMETERS)


# Scales every parameter to 0..1, limits holds (low, high, on a log scale) per parameter
def scale(configurations, limits):
    values = np.atleast_2d(np.array(configurations, dtype=float))
    columns = []
    for column, (low, high, log) in zip(values.T, limits):
        if log:
            column, low, high = np.log(column), np.log(low), np.log(high)
        columns.append((column - low) / (high - low))
    return np.column_stack(columns)


# Turns scaled points back into configurations
def unscale(points, limits):
    columns = []
    for column, (low, high, log), decimals in zip(points.T, limits, DECIMALS):
        if log:
            column = np.exp(np.log(low) + column * (np.log(high) - np.log(low)))
        else:
            column = low + column * (high - low)
        columns.append(np.round(column, decimals))
    return np.column_stack(columns)


# The five parameters, their squares and their products
def quadratic_terms(points):
    count = points.shape[1]
    products = [points[:, i] * points[:, j] for i in range(count) for j in range(i + 1, count)]
    return np.column_stack([points, points ** 2] + products)


# A column per scenario, because some scenarios are harder than others
def scenario_columns(runs):
    names = sorted({run["scenario"] for run in runs})
    return np.array([[float(run["scenario"] == name) for name in names] for run in runs])


# True when a point is too close to one that is already chosen
def too_close(point, chosen, distance):
    return any(np.linalg.norm(point - other) < distance for other in chosen)


def show(configuration):
    return ", ".join(f"{value:g}" for value in configuration)
