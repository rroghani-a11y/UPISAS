# The regression behind the middle row.
# Trained on 444 earlier runs in light, middle and heavy traffic that kept one configuration.
import numpy as np

from regression import (configuration_of, quadratic_terms, read_runs, scale, scenario_columns, show, too_close,
                        unscale)

# Settings
# Low, high and log scale of every parameter
LIMITS = [(100, 3000, True), (5, 236, True), (0.9, 3.0, False), (10, 80, True), (0.0, 0.6, False)]
RUN_NOISE = {"light": 0.018, "middle": 0.035, "heavy": 0.06}    # spread of the median of one run
TERM_SPREAD = 0.08                # expected size of a weight, fitted the data best
CAR_LEVELS = [600, 725, 850]      # middle traffic
RANDOM_POINTS = 20000
POOL_SEED, DRAW_SEED = 20261125, 9616
PROPOSALS = 2
MIN_DISTANCE = 0.12
MAX_DISTANCE = 0.25               # stay near configurations with at least three runs

# The configuration used until then and three good ones of the earlier runs, all raced anyway
CURRENT = (686, 69, 1.27, 29, 0.21)
GOOD = [(234, 23, 1.42, 20, 0.04), (2400, 20, 2.0, 20, 0.0), (611, 191, 1.07, 43, 0.35)]

# Clearly worse in the earlier runs, so no proposal near them
WORSE = [(62, 58, 1.38, 15, 0.25), (90, 140, 1.0, 60, 0.2), (110, 10, 0.81, 18, 0.09),
         (686, 69, 1.27, 29, 1.0), (1000, 5, 1.6, 29, 0.6), (1000000, 1, 1.27, 29, 0.21)]


# Values outside the limits count as the limit
def to_points(configurations):
    return np.clip(scale(np.maximum(configurations, 1e-9), LIMITS), 0, 1)


# Quadratic terms, and how each parameter changes with the number of cars and with many slowed roads
def all_terms(points, cars, many_slowed):
    cars = np.log(np.broadcast_to(cars, len(points)) / 750)[:, None]
    many_slowed = np.broadcast_to(many_slowed, len(points))[:, None]
    return np.hstack([quadratic_terms(points), points * cars, points * many_slowed])


# Bayesian ridge regression, returns the weights of the configuration terms and their uncertainty
def fit(runs, points):
    cars = np.array([float(run["cars"]) for run in runs])
    many_slowed = np.array([float(run["many_slowed"]) for run in runs])
    medians = np.array([float(run["median"]) for run in runs])
    trust = np.array([1 / RUN_NOISE[run["traffic"]] ** 2 for run in runs])

    terms = all_terms(points, cars, many_slowed)
    scenarios = scenario_columns(runs)
    columns = np.hstack([terms, scenarios])
    penalties = np.array([1 / TERM_SPREAD ** 2] * terms.shape[1] + [1e-4] * scenarios.shape[1])

    matrix = columns.T @ (columns * trust[:, None]) + np.diag(penalties)
    weights = np.linalg.solve(matrix, columns.T @ (trust * medians))
    uncertainty = np.linalg.inv(matrix)
    count = terms.shape[1]
    return weights[:count], uncertainty[:count, :count]


# Terms minus those of the current configuration, averaged over middle traffic
def terms_to_current(points):
    current = to_points([CURRENT])
    return np.mean([all_terms(points, cars, 0) - all_terms(current, cars, 0) for cars in CAR_LEVELS], axis=0)


def spread(terms, uncertainty):
    return np.sqrt(np.einsum("ij,jk,ik->i", terms, uncertainty, terms))


# Configurations that had at least three runs in middle traffic
def well_measured(runs):
    configurations = [configuration_of(run) for run in runs if run["traffic"] == "middle"]
    return [c for c in set(configurations) if configurations.count(c) >= 3]


if __name__ == "__main__":
    runs = read_runs("earlier_runs")
    configurations = [configuration_of(run) for run in runs]
    weights, uncertainty = fit(runs, to_points(configurations))
    print(f"{len(runs)} runs, {len(set(configurations))} configurations")

    # Random configurations near well-measured ones, where the model is not too unsure
    pool = np.random.default_rng(POOL_SEED).random((RANDOM_POINTS, 5))
    known = to_points(well_measured(runs))
    distance = np.min(np.linalg.norm(pool[:, None, :] - known[None, :, :], axis=2), axis=1)
    usual_spread = np.median(spread(terms_to_current(to_points(sorted(set(configurations)))), uncertainty))
    allowed = (distance <= MAX_DISTANCE) & (spread(terms_to_current(pool), uncertainty) <= 2 * usual_spread)
    pool = pool[allowed]
    candidates = unscale(pool, LIMITS)
    candidate_points = to_points(candidates)
    far_from_worse = [not too_close(point, to_points(WORSE), MIN_DISTANCE) for point in candidate_points]
    pool, candidates = pool[far_from_worse], candidates[far_from_worse]
    candidate_points = candidate_points[far_from_worse]

    # Thompson sampling: draw one possible model and take its lowest configuration
    generator = np.random.default_rng(DRAW_SEED)
    root = np.linalg.cholesky((uncertainty + uncertainty.T) / 2 + 1e-12 * np.eye(len(weights)))
    terms = terms_to_current(pool)
    chosen = list(to_points([CURRENT] + GOOD))
    proposals = []
    while len(proposals) < PROPOSALS:
        drawn = weights + root @ generator.standard_normal(len(weights))
        for i in np.argsort(terms @ drawn):
            if not too_close(candidate_points[i], chosen, MIN_DISTANCE):
                chosen.append(candidate_points[i])
                proposals.append(candidates[i])
                print(f"proposal: {show(candidates[i])}")
                break

    # The second proposal did well in new runs, and so did the point halfway to the current configuration
    print(f"halfway: {show((proposals[-1] + np.array(CURRENT)) / 2)}, rounded this is the middle row")
