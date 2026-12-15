# Draws the three figures of the evaluation into figures/.
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from runs import HERE, differences, read_runs, read_table, scenario_column, scenario_means, summary

# Colours
INK, GREY, GRID = "#1a1a1a", "#666666", "#dddddd"
BLUE, ORANGE, GREEN = "#2a78d4", "#e8590c", "#2f9e77"
ROW_COLOURS = {"light": "#9dc8f7", "middle": "#519ced", "heavy": "#0f4a96"}

LEVELS = ["light", "middle", "heavy"]
WIDTH = 3.45    # inches, one column of the report

plt.rcParams.update({
    "font.size": 7,
    "font.family": "DejaVu Sans",
    "axes.edgecolor": GREY,
    "axes.linewidth": 0.6,
    "axes.labelcolor": INK,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.axisbelow": True,
    "xtick.color": GREY,
    "ytick.color": GREY,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "pdf.fonttype": 42,
})


def save(figure, name):
    figure.savefig(HERE / "figures" / f"{name}.pdf")
    plt.close(figure)


# ---------- Two scenarios and the rows our strategy applied ----------
# Grey areas for the time in which roads are slowed
def draw_slowed_roads(axis, events):
    slowed_at = {}
    for event in events:
        group = event["what"].split()[0]
        if event["what"].endswith("slowed"):
            slowed_at[group] = event["tick"]
        elif event["what"].endswith("reopened"):
            axis.axvspan(slowed_at.pop(group), event["tick"], ymin=0.14, color="#eeeeee", lw=0)
            axis.text(event["tick"] - 60, 1340, "roads slowed", ha="right", va="top", color=GREY, fontsize=6)


# Strip at the bottom with the row in force
def draw_rows(axis, commands):
    starts = [int(command["tick"]) for command in commands] + [10000]
    for command, start, end in zip(commands, starts, starts[1:]):
        row = command["configuration"]
        axis.axvspan(start, end, ymin=0, ymax=0.11, color=ROW_COLOURS[row], lw=0)
        if end - start > 520:
            axis.text((start + end) / 2, 140, row, ha="center", va="center", fontsize=6,
                      color=INK if row == "light" else "white")


def draw_scenarios():
    scenarios = {s["name"]: s for s in json.load(open(HERE.parent / "scenarios" / "main.json"))}
    readings = read_table("example_runs_readings")
    commands = read_table("example_runs_commands")
    titles = {
        "main_012": "(a) car count rises and falls, one junction group slowed",
        "main_005": "(b) car count passes all three levels, no road slowed",
    }

    figure, axes = plt.subplots(2, 1, figsize=(WIDTH, 3.0), sharex=True)
    for axis, (name, title) in zip(axes, titles.items()):
        ticks = [0] + [int(r["tick"]) for r in readings if r["scenario"] == name]
        cars = [int(r["cars"]) for r in readings if r["scenario"] == name]

        draw_slowed_roads(axis, scenarios[name]["events"])
        for limit in (500, 950):
            axis.axhline(limit, color=GRID, lw=0.6, zorder=0)
        axis.step(ticks, cars[:1] + cars, where="post", color=INK, lw=1.2)
        draw_rows(axis, [c for c in commands if c["scenario"] == name])

        axis.set_xlim(0, 10000)
        axis.set_ylim(60, 1400)
        axis.set_yticks([250, 500, 750, 950, 1250])
        axis.set_title(title, fontsize=7, loc="left", color=INK, pad=3)
        axis.set_ylabel("cars")

    axes[0].text(9950, 520, "light up to 500", ha="right", va="bottom", fontsize=6, color=GREY)
    axes[0].text(9950, 970, "heavy from 950", ha="right", va="bottom", fontsize=6, color=GREY)
    axes[1].set_xlabel("simulation tick")
    figure.text(0.985, 0.012, "bottom strip: configuration applied by our strategy", ha="right", va="bottom",
                fontsize=6, color=GREY)
    figure.tight_layout(pad=0.4, h_pad=0.8, rect=(0, 0.03, 1, 1))
    save(figure, "fig_scenarios")


# ---------- Our strategy minus the two baselines, one mark per scenario ----------
def draw_results():
    figure, axes = plt.subplots(2, 1, figsize=(WIDTH, 3.5))
    titles = {"default_start": "(a) default start", "mistuned_start": "(b) mistuned start"}

    for axis, (experiment, title) in zip(axes, titles.items()):
        runs = read_runs(experiment)
        traffic = scenario_column(runs, "traffic")
        means = scenario_means(runs, "median", 5)
        to_step = differences(means, "ours", "step")
        to_reactive = differences(means, "ours", "reactive")

        # Sorted by traffic level, then by the lead over the step strategy
        order = sorted(means, key=lambda s: (LEVELS.index(traffic[s]), to_step[s]))
        x = range(len(order))
        axis.axhline(0, color=INK, lw=0.7)
        axis.plot(x, [to_step[s] for s in order], "o", ms=3.4, color=ORANGE, mec="white", mew=0.4,
                  label="ours minus step strategy")
        axis.plot(x, [to_reactive[s] for s in order], "s", ms=3.2, color=GREEN, mec="white", mew=0.4,
                  label="ours minus reactive strategy")

        # Names of the traffic levels with a line between them
        start = 0
        for level in LEVELS:
            count = sum(traffic[s] == level for s in order)
            if start > 0:
                axis.axvline(start - 0.5, color=GRID, lw=0.6)
            axis.text(start + count / 2 - 0.5, -0.475, level + " traffic", ha="center", va="bottom",
                      fontsize=6, color=GREY)
            start += count

        axis.set_xlim(-0.8, len(order) - 0.2)
        axis.set_ylim(-0.48, 0.08)
        axis.set_xticks([])
        axis.set_yticks([-0.4, -0.3, -0.2, -0.1, 0])
        axis.yaxis.grid(True, color=GRID, lw=0.5)
        axis.set_title(f"{title}, {len(order)} scenarios", fontsize=7, loc="left", color=INK, pad=3)
        axis.set_ylabel("difference in median\ntrip overhead")

    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper center", ncol=2, frameon=False, fontsize=6.5,
                  handletextpad=0.2, columnspacing=1.5, borderpad=0)
    figure.supxlabel("one mark per scenario; below zero, our strategy is lower", fontsize=6.5, color=INK)
    figure.tight_layout(pad=0.4, h_pad=0.9, rect=(0, 0, 1, 0.95))
    save(figure, "fig_results")


# ---------- Our strategy minus one row kept for the whole run ----------
def draw_switching():
    switching = scenario_means(read_runs("switching_test"), "median", 3)
    middle_row = scenario_means(read_runs("middle_row"), "median", 4)
    lines = {
        "light configuration only": differences(switching, "ours", "light_only"),
        "middle configuration only": differences(switching, "ours", "middle_only"),
        "heavy configuration only": differences(switching, "ours", "heavy_only"),
        "middle configuration only\n(middle-row exp.)": differences(middle_row, "ours", "middle_only"),
    }

    figure, axis = plt.subplots(figsize=(WIDTH, 1.6))
    axis.axvline(0, color=INK, lw=0.7)
    for y, values in enumerate(lines.values()):
        mean, error, lower = summary(values.values())
        interval = [mean - 1.645 * error, mean + 1.645 * error]    # 90%
        axis.plot(interval, [y, y], color=BLUE, lw=1.4, solid_capstyle="round")
        axis.plot([mean], [y], "o", ms=4.5, color=BLUE, mec="white", mew=0.5)
        axis.text(0.006, y, f"{mean:+.3f}, lower in {lower} of {len(values)}", va="center", fontsize=6, color=INK)

    axis.set_yticks(range(len(lines)), list(lines), color=INK, fontsize=6.5)
    axis.set_ylim(len(lines) - 0.4, -0.6)
    axis.set_xlim(-0.032, 0.042)
    axis.set_xticks([-0.03, -0.02, -0.01, 0], ["-0.03", "-0.02", "-0.01", "0"], fontsize=6)
    axis.xaxis.grid(True, color=GRID, lw=0.5)
    axis.tick_params(axis="y", length=0)
    figure.supxlabel("ours minus the fixed configuration, with 90% interval", fontsize=6.5, color=INK)
    figure.tight_layout(pad=0.4)
    save(figure, "fig_switching")


if __name__ == "__main__":
    draw_scenarios()
    draw_results()
    draw_switching()
