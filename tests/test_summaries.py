"""Tests for the result summaries in ``whispy/utils/summaries.py``."""
import math

import pandas as pd
import pytest

import whispy
from whispy.utils import (ResultsAutosaver, abx_summary, scale_test_summary,
                          wilson_interval)


def abx_results(outcomes):
    """ABX results with one row per (pair name, correct) tuple."""
    return pd.DataFrame([
        {"section_name": pair, "a": "ref", "b": "proc", "x": "ref",
         "correct_bool": correct, "rt": 1.0}
        for pair, correct in outcomes])


def scale_results(answers):
    """ScaleTest results with one row per (stimulus, question, answer)."""
    return pd.DataFrame([
        {"stimulus": stimulus, "question": question, "answer": answer}
        for stimulus, question, answer in answers])


# ------------------------------------------------------------ Wilson interval
def test_wilson_interval_is_not_degenerate_at_perfect_score():
    lower, upper = wilson_interval(1.0, 4)
    assert upper == pytest.approx(1.0)
    assert 0.0 < lower < 0.99  # normal approximation would give lower == 1.0


def test_wilson_interval_contains_p_and_respects_ci_level():
    lower, upper = wilson_interval(0.7, 20, ci=0.95)
    assert lower < 0.7 < upper
    lower99, upper99 = wilson_interval(0.7, 20, ci=0.99)
    assert lower99 < lower and upper99 > upper  # wider at higher confidence


def test_wilson_interval_matches_a_known_value():
    # 8 of 10 correct, 95 %: the textbook Wilson interval is 49.0 % - 94.3 %
    lower, upper = wilson_interval(0.8, 10)
    assert lower == pytest.approx(0.4902, abs=1e-4)
    assert upper == pytest.approx(0.9433, abs=1e-4)


def test_wilson_interval_without_observations_is_the_full_range():
    assert wilson_interval(0.5, 0) == (0.0, 1.0)


# ------------------------------------------------------------------------ ABX
def test_abx_summary_has_one_row_per_pair_and_overall_last():
    results = abx_results(
        [("pair2", True)] * 3 + [("pair2", False)]
        + [("pair1", True)] * 2 + [("pair1", False)] * 2)

    summary = abx_summary(results)

    assert list(summary.index) == ["pair1", "pair2", "overall"]
    assert summary.index.name == "section_name"
    assert list(summary.columns) == [
        "n", "n_correct", "percent_correct", "ci_low", "ci_high"]
    assert list(summary["n"]) == [4, 4, 8]
    assert list(summary["n_correct"]) == [2, 3, 5]
    assert list(summary["percent_correct"]) == [50.0, 75.0, 62.5]


def test_abx_summary_counts_are_integers():
    summary = abx_summary(abx_results([("pair1", True), ("pair1", False)]))
    assert summary["n"].dtype.kind == "i"
    assert summary["n_correct"].dtype.kind == "i"


def test_abx_summary_interval_is_the_wilson_interval_in_percent():
    results = abx_results([("pair1", True)] * 8 + [("pair1", False)] * 2)
    summary = abx_summary(results)
    assert summary.loc["overall", "ci_low"] == 49.0
    assert summary.loc["overall", "ci_high"] == 94.3
    wider = abx_summary(results, ci=0.99)
    assert wider.loc["overall", "ci_low"] < 49.0
    assert wider.loc["overall", "ci_high"] > 94.3


def test_abx_summary_of_a_perfect_score_has_an_interval_below_100():
    summary = abx_summary(abx_results([("pair1", True)] * 4))
    assert summary.loc["pair1", "percent_correct"] == 100.0
    assert summary.loc["pair1", "ci_low"] < 99.0
    assert summary.loc["pair1", "ci_high"] == 100.0


def test_abx_summary_without_the_group_column_is_only_overall():
    results = abx_results([("pair1", True), ("pair2", False)])
    summary = abx_summary(results.drop(columns="section_name"))
    assert list(summary.index) == ["overall"]
    assert summary.loc["overall", "percent_correct"] == 50.0


def test_abx_summary_can_group_by_another_column():
    results = abx_results([("pair1", True), ("pair1", False)])
    results["block_name"] = ["day1", "day2"]
    summary = abx_summary(results, group_col="block_name")
    assert list(summary.index) == ["day1", "day2", "overall"]
    assert list(summary["percent_correct"]) == [100.0, 0.0, 50.0]


def test_abx_summary_of_no_trials_is_an_empty_overall_row():
    summary = abx_summary(abx_results([("pair1", True)]).iloc[:0])
    assert list(summary.index) == ["overall"]
    assert summary.loc["overall", "n"] == 0
    assert math.isnan(summary.loc["overall", "percent_correct"])
    assert summary.loc["overall", "ci_low"] == 0.0
    assert summary.loc["overall", "ci_high"] == 100.0


def test_abx_summary_reads_a_csv_and_gives_the_same_table(tmp_path):
    results = abx_results(
        [("pair1", True), ("pair1", False), ("pair2", True)])
    path = tmp_path / "abx.csv"
    results.to_csv(path, index=False)
    pd.testing.assert_frame_equal(abx_summary(path), abx_summary(results))
    pd.testing.assert_frame_equal(abx_summary(str(path)), abx_summary(results))


def test_abx_summary_does_not_change_the_results():
    results = abx_results([("pair1", True), ("pair2", False)])
    before = results.copy()
    abx_summary(results)
    pd.testing.assert_frame_equal(results, before)


def test_abx_summary_names_a_missing_column():
    with pytest.raises(ValueError, match="'correct_bool'"):
        abx_summary(pd.DataFrame({"section_name": ["pair1"]}))


def write_abx_csv(tmp_path, cells):
    """Write an ABX CSV whose correct_bool column holds the given cells."""
    path = tmp_path / "abx.csv"
    path.write_text("section_name,correct_bool,rt\n"
                    + "".join(f"pair1,{cell},1.0\n" for cell in cells),
                    encoding="utf-8")
    return path


@pytest.mark.parametrize("true, false", [
    ("True", "False"), ("TRUE", "FALSE"), ("true", "false"), ("1", "0")])
def test_abx_summary_reads_the_accepted_spellings_of_true_and_false(
        tmp_path, true, false):
    path = write_abx_csv(tmp_path, [true, false, false, false])
    summary = abx_summary(path)
    assert summary.loc["overall", "n_correct"] == 1
    assert summary.loc["overall", "percent_correct"] == 25.0


@pytest.mark.parametrize("cells", [
    ["WAHR", "FALSCH", "FALSCH", "FALSCH"],
    ["yes", "no", "no", "no"],
    ["TRUE", "FALSE", "FALSE", "no"],
    ["1", "0", "0", "2"],
])
def test_abx_summary_refuses_any_other_value_and_names_it(tmp_path, cells):
    # A German spreadsheet writes WAHR/FALSCH; any non-empty text used to
    # count as correct, so 1 of 4 was reported as 100 %.
    with pytest.raises(ValueError, match="correct_bool") as error:
        abx_summary(write_abx_csv(tmp_path, cells))
    unknown = [cell for cell in cells
               if cell.lower() not in {"true", "false", "1", "0"}]
    assert unknown[0] in str(error.value)


def test_abx_summary_counts_an_empty_cell_as_incorrect(tmp_path):
    path = write_abx_csv(tmp_path, ["True", "False", "False", ""])
    summary = abx_summary(path)
    assert summary.loc["overall", "n"] == 4
    assert summary.loc["overall", "n_correct"] == 1


def test_abx_summary_of_a_boolean_column_with_a_missing_value():
    results = abx_results([("pair1", True), ("pair1", False),
                           ("pair1", None), ("pair1", True)])
    summary = abx_summary(results)
    assert summary.loc["overall", "n"] == 4
    assert summary.loc["overall", "n_correct"] == 2


def test_abx_summary_without_correct_bool_compares_selected_and_correct():
    # All four answers are wrong: 0 %, not the 100 % that the truth value
    # of the letters "A"/"B" gives.
    results = pd.DataFrame({"section_name": ["pair1"] * 4,
                            "correct": list("ABAB"),
                            "selected": list("BABA"), "rt": 1.0})
    assert abx_summary(results).loc["overall", "percent_correct"] == 0.0
    results["selected"] = ["A", "A", None, "B"]
    summary = abx_summary(results)
    assert summary.loc["overall", "n_correct"] == 2


def test_summaries_name_a_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError, match="nothing.csv"):
        abx_summary(tmp_path / "nothing.csv")
    with pytest.raises(FileNotFoundError, match="nothing.csv"):
        scale_test_summary(tmp_path / "nothing.csv")


def test_summaries_name_an_autosaver_file_before_the_first_trial(tmp_path):
    # An autosaver reserves its file at construction, so a run that stops
    # before the first trial leaves an empty file behind.
    path = ResultsAutosaver("abx", tmp_path).path
    for summary in (abx_summary, scale_test_summary):
        with pytest.raises(ValueError, match="is empty: the run stopped"
                                             " before the first trial"):
            summary(path)


# ----------------------------------------------------------------- scale test
def test_scale_test_summary_is_a_stimulus_by_question_table():
    results = scale_results([
        (2, "quality", 60), (2, "loudness", 4),
        (1, "quality", 80), (1, "loudness", 2)])

    summary = scale_test_summary(results)

    assert list(summary.index) == ["1", "2"]
    assert list(summary.columns) == ["loudness", "quality"]
    assert summary.loc["1", "quality"] == 80
    assert summary.loc["2", "loudness"] == 4


def test_scale_test_summary_averages_repeated_stimuli_to_one_decimal():
    results = scale_results([
        ("s1", "quality", 1), ("s1", "quality", 2), ("s1", "quality", 2)])
    assert scale_test_summary(results).loc["s1", "quality"] == 1.7


def test_scale_test_summary_keeps_an_unanswered_cell_as_missing():
    results = scale_results([
        ("s1", "quality", 50), ("s1", "comment", "nice"),
        ("s2", "quality", 70)])
    summary = scale_test_summary(results)
    assert list(summary.columns) == ["comment", "quality"]
    assert summary["comment"].isna().all()
    assert list(summary["quality"]) == [50, 70]


def test_scale_test_summary_reads_a_csv_and_gives_the_same_table(tmp_path):
    results = scale_results([
        (1, "quality", 80), (2, "quality", 60), (1, "loudness", 2.5)])
    path = tmp_path / "scale.csv"
    results.to_csv(path, index=False)
    pd.testing.assert_frame_equal(
        scale_test_summary(path), scale_test_summary(results))


def test_scale_test_summary_names_the_missing_columns():
    with pytest.raises(ValueError, match="'question', 'answer'"):
        scale_test_summary(pd.DataFrame({"stimulus": [1]}))


# -------------------------------------------------------------------- exports
def test_summaries_are_exported_from_the_package():
    assert whispy.abx_summary is abx_summary
    assert whispy.scale_test_summary is scale_test_summary
