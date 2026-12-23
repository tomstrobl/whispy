"""Tests for results naming, saving, and crash-safe autosaving (no GUI)."""
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from whispy.utils import ResultsAutosaver, participant_id_from_consent, save_results
from whispy.utils.results import _sanitize


@pytest.fixture
def df():
    return pd.DataFrame({"trial_id": [1, 2], "selected": ["A", "B"]})


# ------------------------------------------------------------- save_results
def test_save_results_with_participant_id(tmp_path, df):
    path = save_results(df, "abx", results_dir=tmp_path, participant_id="HPo1")
    assert path.exists()
    assert path.name.startswith("abx_HPo1_")
    assert len(pd.read_csv(path)) == 2


def test_save_results_fallback_number_iterates(tmp_path, df):
    first = save_results(df, "abx", results_dir=tmp_path)
    second = save_results(df, "abx", results_dir=tmp_path)
    assert first.name.startswith("abx_0001_")
    assert second.name.startswith("abx_0002_")


def test_digit_participant_id_does_not_move_fallback_number(tmp_path, df):
    # Four one-digit pid_* answers give an id such as "0412"; its file looks
    # like a fallback file, but the next participant without an id is 0001.
    save_results(df, "abx", results_dir=tmp_path, participant_id="0412")
    path = save_results(df, "abx", results_dir=tmp_path)
    assert path.name.startswith("abx_0001_")


def test_participant_id_9999_does_not_break_later_saves(tmp_path, df):
    save_results(df, "abx", results_dir=tmp_path, participant_id="9999")
    path = save_results(df, "abx", results_dir=tmp_path)
    assert path.name.startswith("abx_0001_")
    saver = ResultsAutosaver("abx", results_dir=tmp_path)
    assert saver.path.name.startswith("abx_0002_")


def test_other_experiment_with_longer_name_is_not_counted(tmp_path, df):
    save_results(df, "abx_2", results_dir=tmp_path)
    save_results(df, "abx_2", results_dir=tmp_path)
    path = save_results(df, "abx", results_dir=tmp_path)
    assert path.name.startswith("abx_0001_")


def test_fallback_number_counts_suffixed_files(tmp_path, df):
    # A same-second clash gets a "_2" suffix; that file still holds 0001.
    (tmp_path / "abx_0001_20261214_120000.csv").touch()
    (tmp_path / "abx_0001_20261214_120000_2.csv").touch()
    (tmp_path / "abx_0002_20261214_120001_2.csv").touch()
    path = save_results(df, "abx", results_dir=tmp_path)
    assert path.name.startswith("abx_0003_")


def test_save_results_sanitizes_participant_id(tmp_path, df):
    path = save_results(df, "abx", results_dir=tmp_path, participant_id="a/b c")
    assert "/" not in path.name.replace(str(tmp_path), "")
    assert path.exists()


@pytest.mark.parametrize("participant_id, expected", [
    ("ÖPo1", "ÖPo1"), ("ÜPo1", "ÜPo1"), ("HÖo1", "HÖo1"),
    ("O\u0308Po1", "ÖPo1"),            # Ö as O and a combining mark
    ("ñéßøŁ7", "ñéßøŁ7"), ("Жд中1", "Жд中1"),
    ("कि1", "कि1"),                     # a vowel sign with no composed form
    ("Ö/Ü: *?\"<>|\\1", "Ö_Ü_1"), ("Ö\n\t\x001\u200b", "Ö_1"),
    ("／", "unknown"),
])
def test_participant_id_keeps_its_letters_in_the_file_name(
        tmp_path, df, participant_id, expected):
    path = save_results(df, "abx", results_dir=tmp_path,
                        participant_id=participant_id)
    assert re.fullmatch(rf"abx_{expected}_\d{{8}}_\d{{6}}\.csv", path.name)
    assert [file.name for file in tmp_path.iterdir()] == [path.name]


def test_ascii_participant_ids_give_the_same_file_name_as_before():
    # Every pair of ASCII characters between two letters and at the ends.
    chars = [chr(code) for code in range(128)]
    for one in chars:
        for two in chars:
            for text in (one + two, f"a{one}{two}b"):
                before = re.sub(r"[^0-9A-Za-z._-]+", "_", text.strip())
                assert _sanitize(text) == (before.strip("_") or "unknown")


def test_autosaver_file_name_keeps_the_letters_of_the_id(tmp_path, df):
    savers = [ResultsAutosaver("abx", results_dir=tmp_path, participant_id=pid)
              for pid in ("ÖPo1", "ÜPo1", "O\u0308Po1")]
    for saver in savers:
        saver.save(df)
        assert len(pd.read_csv(saver.path)) == 2
    assert len({saver.path for saver in savers}) == 3
    assert [saver.path.name[:8] for saver in savers] == [
        "abx_ÖPo1", "abx_ÜPo1", "abx_ÖPo1"]


def test_ids_with_letters_or_foreign_digits_do_not_move_fallback_number(
        tmp_path, df):
    for participant_id in ("ÖPo1", "٠٠٠١"):  # Arabic digits for 0001
        save_results(df, "abx", results_dir=tmp_path,
                     participant_id=participant_id)
    path = save_results(df, "abx", results_dir=tmp_path)
    assert path.name.startswith("abx_0001_")


def test_save_results_never_overwrites(tmp_path, df):
    paths = {save_results(df, "abx", results_dir=tmp_path,
                          participant_id="HPo1").name for _ in range(3)}
    assert len(paths) == 3


# --------------------------------------------------------- ResultsAutosaver
def test_autosaver_reserves_path_at_construction(tmp_path):
    saver = ResultsAutosaver("abx", results_dir=tmp_path, participant_id="HPo1")
    assert saver.path.exists()
    assert saver.path.name.startswith("abx_HPo1_")


def test_autosaver_rewrites_atomically(tmp_path, df):
    saver = ResultsAutosaver("abx", results_dir=tmp_path)
    saver.save(df.iloc[:1])
    assert len(pd.read_csv(saver.path)) == 1

    path = saver.save(df)
    back = pd.read_csv(saver.path)
    assert path == saver.path
    assert list(back["selected"]) == ["A", "B"]
    assert not list(Path(tmp_path).glob("*.tmp"))


def test_autosaver_ignores_empty_results(tmp_path, df):
    saver = ResultsAutosaver("abx", results_dir=tmp_path)
    saver.save(df)
    saver.save(None)
    saver.save(pd.DataFrame())
    assert len(pd.read_csv(saver.path)) == 2


def test_autosaver_new_run_new_file(tmp_path, df):
    first = ResultsAutosaver("abx", results_dir=tmp_path, participant_id="HPo1")
    first.save(df)
    second = ResultsAutosaver("abx", results_dir=tmp_path, participant_id="HPo1")
    assert second.path != first.path
    assert len(pd.read_csv(first.path)) == 2  # earlier run untouched


def test_autosaver_fallback_number(tmp_path):
    saver = ResultsAutosaver("abx", results_dir=tmp_path)
    assert saver.path.name.startswith("abx_0001_")


# ------------------------------------------- participant_id_from_consent
def test_participant_id_from_consent():
    results = pd.DataFrame({
        "question": ["consent", "pid_1", "pid_2", "pid_3", "pid_4"],
        "answer": ["yes", "H", "P", "o", "1"],
    })
    assert participant_id_from_consent(results) == "HPo1"


def test_participant_id_missing_fields_returns_none():
    results = pd.DataFrame({"question": ["pid_1"], "answer": ["H"]})
    assert participant_id_from_consent(results) is None


def test_participant_id_blank_answer_returns_none():
    results = pd.DataFrame({
        "question": ["pid_1", "pid_2", "pid_3", "pid_4"],
        "answer": ["H", "", "o", "1"],
    })
    assert participant_id_from_consent(results) is None


def test_participant_id_blank_answer_after_csv_round_trip_returns_none(tmp_path):
    # A blank field comes back from read_csv as NaN, not as "".
    results = pd.DataFrame({
        "question": ["pid_1", "pid_2", "pid_3", "pid_4"],
        "answer": ["A", "A", "A", ""],
    })
    path = tmp_path / "consent.csv"
    results.to_csv(path, index=False)
    assert participant_id_from_consent(pd.read_csv(path)) is None


@pytest.mark.parametrize("blank", [None, float("nan"), np.nan, pd.NA, "  "])
def test_participant_id_missing_value_returns_none(blank):
    results = pd.DataFrame({
        "question": ["pid_1", "pid_2", "pid_3", "pid_4"],
        "answer": ["H", "P", "o", blank],
    }, dtype=object)
    assert participant_id_from_consent(results) is None


def test_participant_id_numeric_answers_written_as_integers():
    # A numeric question answers with a float; 7.0 must give "7", not "7.0".
    results = pd.DataFrame({
        "question": ["pid_1", "pid_2", "pid_3", "pid_4"],
        "answer": [7.0, np.float64(7.0), 7, np.int64(7)],
    }, dtype=object)
    assert participant_id_from_consent(results) == "7777"


def test_participant_id_non_integral_float_kept():
    results = pd.DataFrame({
        "question": ["pid_1", "pid_2", "pid_3", "pid_4"],
        "answer": ["H", "P", 1.5, "1"],
    }, dtype=object)
    assert participant_id_from_consent(results) == "HP1.51"


def test_participant_id_list_answer_does_not_raise():
    # A multiple-choice answer is a list; pd.isna of a list is an array.
    results = pd.DataFrame({
        "question": ["pid_1", "pid_2", "pid_3", "pid_4"],
        "answer": ["H", "P", ["o"], "1"],
    }, dtype=object)
    assert participant_id_from_consent(results) == "HP['o']1"


def test_participant_id_text_answers_unchanged():
    # Text that looks like a float is what the participant typed: keep it.
    results = pd.DataFrame({
        "question": ["pid_1", "pid_2", "pid_3", "pid_4"],
        "answer": ["7.0", " nan ", "o", "1"],
    })
    assert participant_id_from_consent(results) == "7.0nano1"
