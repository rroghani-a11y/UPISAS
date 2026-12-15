# The regression that proposed the heavy row.
# Trained on 28 configurations that each ran once on the same 12 heavy scenarios.
import numpy as np

from regression import (configuration_of, quadratic_terms, read_runs, scale, scenario_columns, show, too_close,
                        unscale)

# Settings
# Low, high and log scale of every parameter
LIMITS = [(300, 10000, True), (10, 400, True), (0.7, 3.5, False), (10, 120, False), (0.0, 0.6, False)]
PENALTIES = [1e-4, 3e-4, 1e-3, 3e-3, 1e-2, 3e-2, 0.1, 0.3, 1, 3, 10, 30, 100]
RANDOM_POINTS = 4096
SEED = 61002
PROPOSALS = 4
MIN_DISTANCE = 0.15

# The heavy row until then and the two best configurations of the training runs, all three were raced anyway
CURRENT = (1559, 147, 2.2, 29, 0.38)
BEST_MEASURED = [(3623, 234, 1.01, 80, 0.23), (1121, 70, 2.15, 11, 0.27)]


# Ridge regression: median = level of the scenario + quadratic function of the configuration
def fit(points, scenarios, medians, penalty):
    terms = quadratic_terms(points)
    centre = terms.mean(axis=0)
    columns = np.hstack([scenarios, terms - centre])
    # Only the terms of the configuration are penalised, not the scenario levels
    penalties = np.array([0.0] * scenarios.shape[1] + [penalty] * terms.shape[1])
    weights = np.linalg.solve(columns.T @ columns + np.diag(penalties), columns.T @ medians)
    levels, slopes = weights[:scenarios.shape[1]], weights[scenarios.shape[1]:]
    return levels, slopes, centre


def predict(points, slopes, centre):
    return (quadratic_terms(points) - centre) @ slopes


# Leaves one configuration out at a time and measures how well its median is predicted
def left_out_error(points, scenarios, medians, configurations, penalty):
    errors = []
    for configuration in sorted(set(configurations)):
        left_out = np.array([other == configuration for other in configurations])
        levels, slopes, centre = fit(points[~left_out], scenarios[~left_out], medians[~left_out], penalty)
        predicted = scenarios[left_out] @ levels + predict(points[left_out], slopes, centre)
        errors.append(predicted.mean() - medians[left_out].mean())
    return np.sqrt(np.mean(np.square(errors)))


if __name__ == "__main__":
    runs = read_runs("heavy_runs")
    configurations = [configuration_of(run) for run in runs]
    points = scale(configurations, LIMITS)
    scenarios = scenario_columns(runs)
    medians = np.array([float(run["median"]) for run in runs])

    # Train with the penalty that predicts left-out configurations best
    errors = {p: left_out_error(points, scenarios, medians, configurations, p) for p in PENALTIES}
    penalty = min(errors, key=errors.get)
    levels, slopes, centre = fit(points, scenarios, medians, penalty)
    print(f"{len(runs)} runs, penalty {penalty:g}, error on left-out configurations {errors[penalty]:.3f}")

    # Predict many random configurations and take the lowest ones that are not too similar
    candidates = unscale(np.random.default_rng(SEED).random((RANDOM_POINTS, 5)), LIMITS)
    candidate_points = scale(candidates, LIMITS)
    predicted = predict(candidate_points, slopes, centre)
    current = predict(scale([CURRENT], LIMITS), slopes, centre)[0]

    chosen = list(scale([CURRENT] + BEST_MEASURED, LIMITS))
    proposals = 0
    for i in np.argsort(predicted, kind="stable"):
        if proposals == PROPOSALS:
            break
        if not too_close(candidate_points[i], chosen, MIN_DISTANCE):
            chosen.append(candidate_points[i])
            proposals += 1
            print(f"proposal: {show(candidates[i])}, predicted difference {predicted[i] - current:+.3f}")
    print("New runs compared these proposals with the current row, and the last one became the heavy row.")
