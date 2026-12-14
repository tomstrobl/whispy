"""plot_mushra_summary_distribution with and without a caller's ``ax``.

One axes can show only one attribute. With several attributes and ``ax=``
the plot used to draw the first attribute and drop the others without a
message; it now refuses.
"""
import matplotlib

matplotlib.use("Agg", force=True)

import matplotlib.pyplot as plt
import pandas as pd
import pytest

from whispy.utils import Plotting

pytestmark = pytest.mark.filterwarnings(
    "ignore:.*non-interactive.*:UserWarning")


@pytest.fixture(autouse=True)
def _close_figures():
    yield
    plt.close("all")


def _results(attributes):
    rows = []
    for attribute in attributes:
        for stimulus in ("cond_a", "cond_b"):
            for trial, rating in enumerate((20.0, 50.0, 80.0)):
                rows.append({
                    "block": 0, "section": 0, "block_name": "b",
                    "section_name": "s", "attribute": attribute,
                    "reference": "ref", "test": stimulus,
                    "stimulus": stimulus, "trial_id": trial + 1,
                    "rating": rating, "rt": 1.0,
                })
    return pd.DataFrame(rows)


def test_ax_with_two_attributes_raises_and_names_them(tmp_path):
    _, ax = plt.subplots()
    with pytest.raises(ValueError) as error:
        Plotting().plot_mushra_summary_distribution(
            _results(["quality", "width"]), ax=ax, results_dir=tmp_path)
    assert "'quality'" in str(error.value)
    assert "'width'" in str(error.value)
    assert not ax.has_data()
    assert not (tmp_path / "plots").exists()


def test_ax_with_one_attribute_draws_on_that_ax(tmp_path):
    fig, ax = plt.subplots()
    path = Plotting().plot_mushra_summary_distribution(
        _results(["quality"]), ax=ax, results_dir=tmp_path)
    assert path is None
    assert len(fig.axes) == 1
    assert ax.has_data()
    assert ax.get_title().endswith("(Attribute: quality)")


def test_without_ax_draws_one_subplot_per_attribute(tmp_path):
    path = Plotting().plot_mushra_summary_distribution(
        _results(["quality", "width"]), results_dir=tmp_path)
    assert path is not None and path.exists()
    titles = [axis.get_title() for axis in plt.gcf().axes]
    assert titles == [
        "MUSHRA rating distribution (Attribute: quality)",
        "MUSHRA rating distribution (Attribute: width)",
    ]
