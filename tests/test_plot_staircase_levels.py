"""plot_staircase with descriptive level names keeps the config order.

Named levels are plotted at their ``level_index`` with the names as y tick
labels, so the threshold line (a mean level index) sits on the right level.
Numeric levels are plotted as before.
"""
import matplotlib

matplotlib.use("Agg", force=True)

import matplotlib.pyplot as plt
import numpy as np
import pytest

from whispy import Staircase
from whispy.utils import Plotting

LEVELS = ["diff_1dB", "diff_2dB", "diff_4dB", "diff_8dB"]  # hardest -> easiest
ANSWERS = [True, True, True, True, False, False, False, True, True,
           True, True, False, True, True, False, False, True, True, True, True]


@pytest.fixture(autouse=True)
def _close_figures():
    yield
    plt.close("all")


def _run(levels):
    staircase = Staircase(levels=levels, start_index=2, n_down=2, n_up=1,
                          max_reversals=6, max_trials=40,
                          build_screen=lambda level: {"level": level})
    for answer in ANSWERS:
        if staircase.finished:
            break
        staircase.next_screen()
        staircase.update(answer)
    return staircase


def _plot(results, threshold=None):
    fig, ax = plt.subplots()
    Plotting().plot_staircase(results, threshold=threshold, ax=ax, save=False)
    fig.canvas.draw()
    return ax


def _tick_labels(ax):
    """The y tick labels from bottom to top, with their positions."""
    return {tick: label.get_text()
            for tick, label in zip(ax.get_yticks(), ax.get_yticklabels())}


def _threshold_y(ax):
    lines = [line for line in ax.get_lines()
             if str(line.get_label()).startswith("Estimated threshold")]
    assert len(lines) == 1
    return float(np.asarray(lines[0].get_ydata())[0])


def test_named_levels_are_on_the_y_axis_in_config_order():
    results = _run(LEVELS).get_results()
    ax = _plot(results)
    labels = _tick_labels(ax)
    assert list(labels.values()) == LEVELS
    assert list(labels) == [0, 1, 2, 3]


def test_named_levels_trace_follows_the_level_index():
    results = _run(LEVELS).get_results()
    ax = _plot(results)
    trace = ax.get_lines()[0]
    assert list(trace.get_ydata()) == results["level_index"].tolist()


def test_named_levels_threshold_line_is_nearest_the_right_level():
    staircase = _run(LEVELS)
    threshold = staircase.threshold()
    assert threshold == pytest.approx(5 / 3)
    ax = _plot(staircase.get_results(), threshold=threshold)
    y = _threshold_y(ax)
    labels = _tick_labels(ax)
    nearest = min(labels, key=lambda tick: abs(tick - y))
    assert labels[nearest] == LEVELS[int(round(threshold))] == "diff_4dB"


def test_named_levels_reversal_markers_sit_on_the_trace():
    results = _run(LEVELS).get_results()
    ax = _plot(results)
    offsets = ax.collections[0].get_offsets()
    reversals = results[results["reversal"].astype(bool)]
    assert offsets[:, 1].tolist() == reversals["level_index"].tolist()


def test_named_levels_from_a_csv(tmp_path):
    path = tmp_path / "staircase.csv"
    _run(LEVELS).get_results().to_csv(path, index=False)
    ax = _plot(path)
    assert list(_tick_labels(ax).values()) == LEVELS


def test_numeric_levels_plot_the_level_values_as_before():
    numeric = [1.0, 2.0, 4.0, 8.0]
    staircase = _run(numeric)
    results = staircase.get_results()
    ax = _plot(results, threshold=staircase.threshold())
    trace = ax.get_lines()[0]
    assert list(trace.get_ydata()) == results["level"].tolist()
    offsets = ax.collections[0].get_offsets()
    reversals = results[results["reversal"].astype(bool)]
    assert offsets[:, 1].tolist() == reversals["level"].tolist()
    assert _threshold_y(ax) == pytest.approx(staircase.threshold())


def _threshold_label(ax):
    lines = [line for line in ax.get_lines()
             if str(line.get_label()).startswith("Estimated threshold")]
    assert len(lines) == 1
    return lines[0].get_label()


def test_named_levels_threshold_legend_names_the_two_levels():
    staircase = _run(LEVELS)
    ax = _plot(staircase.get_results(), threshold=staircase.threshold())
    assert _threshold_label(ax) == (
        "Estimated threshold (between diff_2dB and diff_4dB)")


def test_named_levels_threshold_legend_on_one_level():
    ax = _plot(_run(LEVELS).get_results(), threshold=2.0)
    assert _threshold_label(ax) == "Estimated threshold (at diff_4dB)"


def test_named_levels_threshold_outside_the_shown_levels_shows_the_number():
    ax = _plot(_run(LEVELS).get_results(), threshold=7.5)
    assert _threshold_label(ax) == "Estimated threshold (7.50)"


def test_numeric_levels_threshold_legend_shows_the_value():
    staircase = _run([1.0, 2.0, 4.0, 8.0])
    threshold = staircase.threshold()
    ax = _plot(staircase.get_results(), threshold=threshold)
    assert _threshold_label(ax) == f"Estimated threshold ({threshold:.2f})"


@pytest.mark.parametrize("levels", [LEVELS, [1.0, 2.0, 4.0, 8.0]])
def test_trial_ticks_are_whole_numbers(levels):
    ax = _plot(_run(levels).get_results())
    ticks = ax.get_xticks()
    assert len(ticks) > 1
    assert all(float(tick).is_integer() for tick in ticks)
