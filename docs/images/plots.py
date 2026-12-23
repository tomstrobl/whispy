#!/usr/bin/env python3
"""Writes the result plots of the README: plot-<test>.png.

    cd docs/images && python plots.py

The plots are whispy's own (``whispy.utils.Plotting``), drawn from the demo
configs in ``configs/`` and answered by simulated listeners with a fixed seed.
No window opens and no sound is played.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import whispy  # noqa: E402
from whispy.utils import Plotting, read_config  # noqa: E402

CONFIGS = REPO / "configs"
rng = np.random.default_rng(7)
plotting = Plotting()


# The light plots are matplotlib's own look. The dark ones are for GitHub's
# dark theme, on its page colour.
DARK_PAGE, DARK_INK = "#0d1117", "#e6edf3"
THEMES = {
    "": ["default"],
    "-dark": ["dark_background", {"figure.facecolor": DARK_PAGE,
                                  "axes.facecolor": DARK_PAGE}],
}
SUFFIX = ""


def new_axes():
    # taller than matplotlib's wide default look, so three plots side by side
    # in the README are not flat
    return plt.subplots(figsize=(6, 4.4))


def write(fig, name):
    path = HERE / f"plot-{name}{SUFFIX}.png"
    if SUFFIX:
        # whispy draws some marks in black (the error bars): make them light
        for mark in fig.findobj(lambda m: hasattr(m, "get_color")
                                and not hasattr(m, "get_text")):
            if matplotlib.colors.same_color(mark.get_color(), "black"):
                mark.set_color(DARK_INK)
            if hasattr(mark, "get_markeredgecolor") and matplotlib.colors.same_color(
                    mark.get_markeredgecolor(), "black"):
                mark.set_markeredgecolor(DARK_INK)
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)
    print("wrote", path.relative_to(REPO))


# --- staircase: whispy's own dry run -----------------------------------------
staircase = whispy.simulate_staircase(str(CONFIGS / "staircase_n_afc.yml"))

# --- ABX: 12 listeners, the easy pair is heard, the hard pair is near chance --
cfg = read_config(str(CONFIGS / "abx.yml"))
rows = []
for listener in range(12):
    for screen in whispy.abx_screens(cfg):
        easy = "easy" in str(screen["a"])
        row = {key: value for key, value in screen.items() if key != "progress"}
        row["correct_bool"] = bool(rng.random() < (0.95 if easy else 0.58))
        rows.append(row)
abx_results = pd.DataFrame(rows)

# --- MUSHRA: 12 listeners, each condition with its own mean rating -----------
cfg = read_config(str(CONFIGS / "drag_and_drop_mushra.yml"))
rows = []
for listener in range(12):
    for screen in whispy.mushra_screens(cfg):
        low, high = (cfg["attributes"][screen["attribute"]]["values"][i]
                     for i in (0, -1))
        for stimulus in screen["test"]:
            share = {2: 0.3, 3: 0.7}.get(stimulus, 0.5) + rng.normal(0, 0.1)
            row = {key: value for key, value in screen.items()
                   if key != "progress"}
            row["test"] = stimulus
            row["rating"] = low + float(np.clip(share, 0, 1)) * (high - low)
            rows.append(row)
mushra_results = pd.DataFrame(rows)

# --- the plots, once for each theme ------------------------------------------
for SUFFIX, style in THEMES.items():
    with plt.style.context(style):
        fig, ax = new_axes()
        plotting.plot_staircase(staircase.get_results(), ax=ax,
                                threshold=staircase.threshold())
        write(fig, "staircase")

        fig, ax = new_axes()
        plotting.plot_abx_accuracy_by_section(abx_results, ax=ax)
        # level labels in two lines, so the bars keep the height of the plot
        ax.set_xticks(ax.get_xticks(), [
            label.get_text().split(" / ")[-1].replace(" (", "\n(")
            for label in ax.get_xticklabels()], rotation=0, ha="center")
        write(fig, "abx")

        fig, ax = new_axes()
        plotting.plot_mushra_mean_ratings(mushra_results, ax=ax)
        write(fig, "mushra")
