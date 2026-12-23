"""Headless smoke tests for whispy.utils.Plotting.

Rendered with the Agg backend, so no display is needed. Each ``plot_*``
method is exercised on synthetic results shaped like the real ones; the key
assertions are "does not raise" plus the save/compose contract (PNG written
by default, nothing written for ``save=False`` or a caller-provided ``ax``).
"""
import random

import matplotlib

matplotlib.use("Agg", force=True)

import matplotlib.pyplot as mpl_plt
import pandas as pd
import pytest

from whispy.utils import Plotting, ResultsAutosaver, save_results

# plt.show() on the Agg backend warns about the non-interactive backend.
pytestmark = pytest.mark.filterwarnings(
    "ignore:.*non-interactive.*:UserWarning")


@pytest.fixture(autouse=True)
def _close_figures():
    yield
    mpl_plt.close("all")


@pytest.fixture
def plotting():
    return Plotting()


@pytest.fixture
def abx_results():
    rng = random.Random(0)
    rows = []
    for i in range(12):
        rows.append({
            "block": 0, "section": i % 2, "trial_id": i + 1,
            "block_name": "ABX", "section_name": f"pair{i % 2 + 1}",
            "a": "ref", "b": "proc", "x": "ref",
            "correct": "A" if i % 2 else "B",
            "selected": "A",
            "correct_bool": rng.random() < 0.8,
            "rt": 0.5 + rng.random(),
        })
    return pd.DataFrame(rows)


@pytest.fixture
def staircase_results():
    rng = random.Random(1)
    rows = []
    for i in range(10):
        rows.append({
            "trial": i + 1, "level_index": i % 4, "level": 10 * (i % 4 + 1),
            "correct": rng.random() < 0.7, "step": "down",
            "reversal": i in (3, 7), "rt": 0.4 + rng.random(),
        })
    return pd.DataFrame(rows)


@pytest.fixture
def mushra_results():
    rng = random.Random(2)
    rows = []
    for attribute in ("roughness", "brightness"):
        for stimulus in ("cond_a", "cond_b", "cond_c"):
            for trial in range(4):
                rows.append({
                    "block": 0, "section": 0, "block_name": "quality",
                    "section_name": "s1", "attribute": attribute,
                    "reference": "ref", "test": stimulus,
                    "stimulus": stimulus, "trial_id": trial + 1,
                    "rating": rng.uniform(0, 100), "rt": 1 + rng.random(),
                })
    return pd.DataFrame(rows)


def _saved_pngs(results_dir):
    return list((results_dir / "plots").glob("*.png"))


# ------------------------------------------------------------- smoke: ABX
def test_abx_plots_save_pngs(plotting, abx_results, tmp_path):
    paths = [
        plotting.plot_abx_accuracy_by_section(abx_results, results_dir=tmp_path),
        plotting.plot_abx_rt_boxplot(abx_results, results_dir=tmp_path),
        plotting.plot_abx_correctness_rt_over_trials(abx_results, results_dir=tmp_path),
    ]
    assert all(p is not None and p.exists() for p in paths)
    assert len(_saved_pngs(tmp_path)) == 3


def test_abx_accuracy_handles_perfect_score(plotting, abx_results, tmp_path):
    perfect = abx_results.assign(correct_bool=True)
    path = plotting.plot_abx_accuracy_by_section(perfect, results_dir=tmp_path)
    assert path.exists()


# ------------------------------------------------------- smoke: staircase
def test_staircase_plots_save_pngs(plotting, staircase_results, tmp_path):
    paths = [
        plotting.plot_staircase(staircase_results, threshold=25.0,
                                results_dir=tmp_path),
        plotting.plot_staircase_rt_boxplot(staircase_results,
                                           results_dir=tmp_path),
        plotting.plot_staircase_correctness_rt_over_trials(
            staircase_results, results_dir=tmp_path),
    ]
    assert all(p is not None and p.exists() for p in paths)


def test_staircase_plot_without_reversal_column(plotting, staircase_results,
                                                tmp_path):
    no_reversal = staircase_results.drop(columns=["reversal"])
    path = plotting.plot_staircase(no_reversal, results_dir=tmp_path)
    assert path.exists()


# --------------------------------------------------------- smoke: MUSHRA
def test_mushra_plots_save_pngs(plotting, mushra_results, tmp_path):
    paths = [
        plotting.plot_mushra_mean_ratings(mushra_results, results_dir=tmp_path),
        plotting.plot_mushra_summary_distribution(mushra_results,
                                                  results_dir=tmp_path),
        plotting.plot_mushra_rt_boxplot(mushra_results, results_dir=tmp_path),
        plotting.plot_mushra_rt_over_trials(mushra_results, results_dir=tmp_path),
    ]
    assert all(p is not None and p.exists() for p in paths)


def test_mushra_summary_scales_height_with_attributes(plotting, mushra_results,
                                                      tmp_path):
    plotting.plot_mushra_summary_distribution(mushra_results,
                                              results_dir=tmp_path)
    fig_two = mpl_plt.gcf()
    assert fig_two.get_size_inches()[1] >= 8  # two attributes → taller figure


# ------------------------------------------- MUSHRA RT: one value per screen
def _mushra_long_form(screen_rts, stimuli=("2", "10", "01", "anchor")):
    """Long-form MUSHRA rows as get_results() writes them: one row per test
    stimulus, every row of a screen carrying that screen's one ``rt``."""
    rows = []
    for trial_id, rt in enumerate(screen_rts, start=1):
        for stimulus in stimuli:
            rows.append({
                "block": 1, "section": trial_id, "trial_id": trial_id,
                "attribute": "quality", "reference": "ref",
                "test": stimulus, "rating": 0.5, "rt": rt,
            })
    return pd.DataFrame(rows)


def test_mushra_rt_over_trials_has_one_point_per_screen(plotting):
    _, ax = mpl_plt.subplots()
    plotting.plot_mushra_rt_over_trials(
        _mushra_long_form([10.0, 20.0, 30.0]), window=2, ax=ax, save=False)
    line = ax.lines[0]
    assert list(line.get_xdata()) == [1, 2, 3]
    assert list(line.get_ydata()) == [10.0, 15.0, 25.0]


def test_mushra_rt_boxplot_counts_each_screen_once(plotting):
    # The last screen has one stimulus, the others four: counted per row,
    # the median would be 20.0; counted per screen it is 25.0.
    results = pd.concat([
        _mushra_long_form([10.0, 20.0, 30.0]),
        _mushra_long_form([100.0], stimuli=("2",)).assign(
            section=4, trial_id=4),
    ], ignore_index=True)
    _, ax = mpl_plt.subplots()
    plotting.plot_mushra_rt_boxplot(results, ax=ax, save=False)
    # Per screen the box spans 17.5 to 47.5 (quartiles of 10, 20, 30, 100);
    # the median is the one horizontal line strictly inside it.
    (box,) = ax.patches
    box_y = box.get_path().vertices[:, 1]
    assert (box_y.min(), box_y.max()) == (17.5, 47.5)
    medians = [line.get_ydata()[0] for line in ax.lines
               if len(set(line.get_ydata())) == 1
               and box_y.min() < line.get_ydata()[0] < box_y.max()]
    assert medians == [25.0]


# --------------------------------------------------- save/compose contract
def test_save_false_writes_nothing(plotting, abx_results, tmp_path):
    path = plotting.plot_abx_rt_boxplot(abx_results, results_dir=tmp_path,
                                        save=False)
    assert path is None
    assert not (tmp_path / "plots").exists()


def test_caller_ax_is_composed_not_saved(plotting, abx_results, tmp_path):
    _, ax = mpl_plt.subplots()
    path = plotting.plot_abx_rt_boxplot(abx_results, ax=ax,
                                        results_dir=tmp_path)
    assert path is None
    assert not (tmp_path / "plots").exists()
    assert ax.get_title() == "ABX RT by correctness"  # it did draw


# ------------------------------------------------------------ read_results
def test_plots_accept_csv_paths(plotting, staircase_results, tmp_path):
    csv = tmp_path / "staircase.csv"
    staircase_results.to_csv(csv, index=False)
    path = plotting.plot_staircase(csv, results_dir=tmp_path)
    assert path.exists()


def test_read_results_aliases_trial_id(plotting, staircase_results):
    renamed = staircase_results.rename(columns={"trial": "trial_id"})
    normalized = plotting.read_results(renamed, kind="staircase")
    assert "trial" in normalized.columns


def test_plots_name_an_autosaver_file_before_the_first_trial(plotting,
                                                            tmp_path):
    # The autosaver's reserved file is empty until the first trial.
    path = ResultsAutosaver("abx", tmp_path).path
    with pytest.raises(ValueError, match="is empty: the run stopped"
                                         " before the first trial"):
        plotting.plot_abx_rt_boxplot(path, results_dir=tmp_path)


# ------------------------------------------------ ids: memory and CSV alike
def _x_labels(plot, results):
    _, ax = mpl_plt.subplots()
    plot(results, ax=ax)
    return [tick.get_text() for tick in ax.get_xticklabels()]


@pytest.mark.parametrize("reference, ids, expected", [
    ("ref", [10, 1, 2], ["ref / 1", "ref / 2", "ref / 10"]),
    (1, [10, 2], ["1 / 2", "1 / 10"]),
    ("ref", ["01", "02", "1.0", "1e3"],
     ["ref / 01", "ref / 1.0", "ref / 02", "ref / 1e3"]),
    ("ref", ["x", "None", "NA"], ["ref / NA", "ref / None", "ref / x"]),
    ("ref", ["b", 10, 2], ["ref / 10", "ref / 2", "ref / b"]),
    (None, [10, 1, 2], ["1", "2", "10"]),
])
def test_mushra_rating_plots_show_every_stimulus_in_order(
        plotting, tmp_path, reference, ids, expected):
    results = pd.DataFrame({
        "reference": pd.Series([reference] * len(ids), dtype=object),
        "test": pd.Series(ids, dtype=object), "attribute": "quality",
        "rating": [float(i) for i in range(len(ids))], "rt": 1.0})
    path = save_results(results, "mushra", tmp_path)
    for plot in (plotting.plot_mushra_mean_ratings,
                 plotting.plot_mushra_summary_distribution):
        for source in (results, path, plotting.read_results(path)):
            assert _x_labels(plot, source) == expected


def test_mushra_means_belong_to_their_stimulus(plotting):
    results = pd.DataFrame({
        "reference": "ref", "test": [10, 1, 2, 10], "attribute": "quality",
        "rating": [100.0, 10.0, 20.0, 50.0], "rt": 1.0})
    _, ax = mpl_plt.subplots()
    plotting.plot_mushra_mean_ratings(results, ax=ax)
    assert list(ax.lines[0].get_ydata()) == [10.0, 20.0, 75.0]


@pytest.mark.parametrize("names, expected", [
    ([10, 1, 2], ["ABX / 1", "ABX / 2", "ABX / 10"]),
    (["1", "01"], ["ABX / 01", "ABX / 1"]),
    (["x", "NA"], ["ABX / NA", "ABX / x"])])
def test_abx_accuracy_shows_every_pair_in_order(
        plotting, tmp_path, names, expected):
    results = pd.DataFrame({"block_name": "ABX", "section_name": names,
                            "correct_bool": [True] + [False] * (len(names) - 1),
                            "rt": 1.0})
    path = save_results(results, "abx", tmp_path)
    for source in (results, path):
        _, ax = mpl_plt.subplots()
        plotting.plot_abx_accuracy_by_section(source, ax=ax)
        assert [t.get_text() for t in ax.get_xticklabels()] == expected
        # the first row is the one correct pair
        heights = [bar.get_height() for bar in ax.patches]
        assert heights[expected.index(f"ABX / {names[0]}")] == 1.0
        assert sum(heights) == 1.0


@pytest.mark.parametrize("levels, axis", [
    ([1, 2, 10], [1, 2, 10]), (["01", "02", "10"], [0, 1, 2]),
    (["none", "NA", "None"], [0, 1, 2])])
def test_staircase_axis_is_the_same_from_memory_and_csv(
        plotting, tmp_path, levels, axis):
    results = pd.DataFrame({
        "trial": [1, 2, 3], "level_index": [0, 1, 2], "level": levels,
        "correct": [True, False, True], "reversal": False, "rt": 1.0})
    for source in (results, save_results(results, "staircase", tmp_path)):
        _, ax = mpl_plt.subplots()
        plotting.plot_staircase(source, ax=ax)
        assert list(ax.lines[0].get_ydata()) == axis
        if axis != levels:
            assert [t.get_text() for t in ax.get_yticklabels()] == levels


# --------------------------------------------------------- reference line
def test_reference_value_is_none_when_unconfigured(plotting, mushra_results):
    assert plotting._resolve_reference_value(mushra_results) is None


def test_reference_value_explicit_wins(plotting, mushra_results):
    value = plotting._resolve_reference_value(mushra_results,
                                              reference_value=50)
    assert value == 50.0


def test_abx_accuracy_without_correct_bool_compares_selected_and_correct(
        plotting):
    # All four answers are wrong: the bar used to reach 1.0 because the
    # letters "A"/"B" are truthy.
    results = pd.DataFrame({"section_name": ["pair1"] * 4,
                            "correct": list("ABAB"),
                            "selected": list("BABA"), "rt": [1.0] * 4})
    _, ax = mpl_plt.subplots()
    plotting.plot_abx_accuracy_by_section(results, ax=ax)
    assert ax.patches[0].get_height() == 0.0


def test_nafc_rows_without_correct_bool_compare_selected_and_correct(
        plotting):
    results = pd.DataFrame({"trial_id": [1, 2, 3], "correct": [2, 1, 3],
                            "selected": [2.0, 3.0, None], "rt": [1.0] * 3})
    plot_df = plotting.read_results(results, kind="n_afc")
    assert plot_df["correct_bool"].tolist() == [True, False, False]


def test_abx_plots_refuse_a_correctness_value_they_cannot_read(
        plotting, tmp_path):
    path = tmp_path / "abx.csv"
    path.write_text("section_name,correct_bool,rt\n"
                    "pair1,WAHR,1.0\npair1,FALSCH,1.0\n", encoding="utf-8")
    for plot in (plotting.plot_abx_accuracy_by_section,
                 plotting.plot_abx_rt_boxplot,
                 plotting.plot_abx_correctness_rt_over_trials):
        with pytest.raises(ValueError, match="'WAHR'"):
            plot(path, save=False)
    assert mpl_plt.get_fignums() == []
