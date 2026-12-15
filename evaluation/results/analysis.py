# Computes the numbers of the report from the run tables and writes them to numbers.md.
import random
import statistics

from runs import HERE, REPETITIONS, differences, read_runs, scenario_column, scenario_means, summary

COLUMNS = ["median", "mean", "p90", "finished_trips", "route_requests"]
LEVELS = ["light", "middle", "heavy"]
FLIPS = 20000


# One-sided sign-flip test, scenarios that first slow the same junction group flip together
def sign_flip_p(values, groups):
    generator = random.Random(1)
    observed = statistics.mean(values.values())
    names = sorted(set(groups[scenario] for scenario in values))
    as_low = 0
    for _ in range(FLIPS):
        sign = {name: generator.choice((1, -1)) for name in names}
        flipped = statistics.mean(value * sign[groups[scenario]] for scenario, value in values.items())
        if flipped <= observed:
            as_low += 1
    return (as_low + 1) / (FLIPS + 1)


# One line that compares two strategies
def compare(label, values, groups):
    mean, error, lower = summary(values.values())
    p = sign_flip_p(values, groups)
    return f"| {label} | {mean:+.4f} | {error:.4f} | {lower} of {len(values)} | {p:.4f} |"


def report_experiment(name):
    runs = read_runs(name)
    groups = scenario_column(runs, "first_slowed")
    traffic = scenario_column(runs, "traffic")
    strategies = sorted({run["strategy"] for run in runs})
    tables = {column: scenario_means(runs, column, REPETITIONS[name]) for column in COLUMNS}
    medians = tables["median"]

    lines = [f"## {name}", "", f"{len(runs)} runs, {len(medians)} complete scenarios", ""]

    # Average of every measure per strategy
    used = [column for column in COLUMNS if tables[column]]
    lines += ["| strategy | " + " | ".join(used) + " |", "|---" * (len(used) + 1) + "|"]
    for strategy in strategies:
        averages = [statistics.mean(row[strategy] for row in tables[column].values()) for column in used]
        lines.append(f"| {strategy} | " + " | ".join(f"{average:.4f}" for average in averages) + " |")

    # Difference in the median, below zero the first strategy is lower
    lines += ["", "| difference in the median | average | standard error | lower in | p |", "|---|---|---|---|---|"]
    pairs = [("ours", other) for other in strategies if other != "ours"]
    if "none" in strategies:
        pairs += [(other, "none") for other in ("step", "reactive") if other in strategies]
    for first, second in pairs:
        lines.append(compare(f"{first} - {second}", differences(medians, first, second), groups))

    # The lead over the reactive strategy per traffic level
    if "reactive" in strategies:
        lead = differences(medians, "ours", "reactive")
        for level in LEVELS:
            part = {scenario: value for scenario, value in lead.items() if traffic[scenario] == level}
            lines.append(compare(f"ours - reactive, {level}", part, groups))
    return lines + [""]


if __name__ == "__main__":
    lines = ["# Numbers of the evaluation", ""]
    for name in REPETITIONS:
        lines += report_experiment(name)
    (HERE / "numbers.md").write_text("\n".join(lines))
    print("\n".join(lines))
