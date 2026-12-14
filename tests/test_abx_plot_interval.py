"""The ABX accuracy plot draws the same Wilson interval as ``abx_summary``.

The interval on this plot is what a researcher reports, so the test reads
the drawn bar heights and error bar ends back from the axes and compares
them with the table ``abx_summary`` gives for the same results.
"""
import matplotlib

matplotlib.use("Agg", force=True)

import matplotlib.pyplot as plt
from matplotlib.container import BarContainer
import pandas as pd
import pytest

from whispy import abx_summary
from whispy.utils import Plotting

# (section_name, trials, correct): a middling, a perfect and a poor pair, of
# different sizes, so every interval has its own width and position.
_PAIRS = [("pair 1", 10, 7), ("pair 2", 8, 8), ("pair 3", 5, 1)]


@pytest.fixture(autouse=True)
def _close_figures():
    yield
    plt.close("all")


def _abx_rows() -> pd.DataFrame:
    rows = []
    for section, trials, correct in _PAIRS:
        for trial in range(trials):
            rows.append({
                "section_name": section,
                "a": "1", "b": "2", "x": "1",
                "correct": "A",
                "selected": "A" if trial < correct else "B",
                "correct_bool": trial < correct,  # a real bool, not a string
                "rt": 1.0,
            })
    return pd.DataFrame(rows)


def _drawn_bars(ax):
    """Return (label, height, interval low, interval high) per drawn bar."""
    (container,) = [c for c in ax.containers if isinstance(c, BarContainer)]
    heights = [patch.get_height() for patch in container.patches]
    _, _, (bar_lines,) = container.errorbar.lines
    ends = [(min(y for _, y in seg), max(y for _, y in seg))
            for seg in bar_lines.get_segments()]
    labels = [tick.get_text() for tick in ax.get_xticklabels()]
    return [(label, height, low, high)
            for label, height, (low, high) in zip(labels, heights, ends)]


@pytest.mark.parametrize("ci", [0.95, 0.8])
def test_abx_accuracy_plot_draws_the_summary_interval(ci):
    results = _abx_rows()
    summary = abx_summary(results, ci=ci).drop(index="overall")

    _, ax = plt.subplots()
    path = Plotting().plot_abx_accuracy_by_section(
        results, ax=ax, save=False, ci=ci)
    assert path is None

    drawn = _drawn_bars(ax)
    assert [label for label, *_ in drawn] == list(summary.index)
    for label, height, low, high in drawn:
        row = summary.loc[label]
        # abx_summary rounds to 0.1 percent.
        assert height * 100 == pytest.approx(row["percent_correct"], abs=0.05)
        assert low * 100 == pytest.approx(row["ci_low"], abs=0.05)
        assert high * 100 == pytest.approx(row["ci_high"], abs=0.05)
        # The interval is a real one, not the whole axis.
        assert (low, high) != (0.0, 1.0)
