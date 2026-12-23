"""Short numeric summaries of results, as tables for a notebook to show."""
from __future__ import annotations

import math
import re
from pathlib import Path
from statistics import NormalDist
from typing import Iterable, Optional, Union

import numpy as np
import pandas as pd

Results = Union[str, Path, pd.DataFrame]


def wilson_interval(p: float, n: int, ci: float = 0.95) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion.

    Unlike the normal approximation, the interval stays meaningful for
    small ``n`` and for ``p`` at 0 or 1 (a participant scoring 100%
    correct gets an interval reaching below 1 instead of a zero-width one).

    Parameters
    ----------
    p : float
        The observed proportion, between 0 and 1.
    n : int
        The number of observations. Without any, the interval is ``(0, 1)``.
    ci : float, optional
        The confidence level. The default is ``0.95``.

    Returns
    -------
    lower, upper : float
        The bounds of the interval, between 0 and 1.
    """
    if n <= 0:
        return 0.0, 1.0
    z = NormalDist().inv_cdf(0.5 + float(ci) / 2)
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / denom
    return max(0.0, center - half), min(1.0, center + half)


# Columns that hold ids: read from a CSV as text, exactly as written, or
# "01" and "1.0" would both come back as the number 1.
_ID_COLUMNS = ("test", "reference", "stimulus", "a", "b", "x", "correct",
               "selected", "question")
# Columns that hold a name or a number: they stay numbers (a numeric staircase
# level has a numeric axis) unless their text says more than the numbers.
_NAME_COLUMNS = ("level", "block_name", "section_name", "attribute")


def _read_csv(path: Path) -> pd.DataFrame:
    """Read a results CSV without changing the ids in it.

    Everything is read as pandas does it, except for the ids, which are text.
    Only an empty cell is a missing id: a stimulus may be called ``NA`` or
    ``None``, which pandas alone would take for a missing value.
    """
    results = pd.read_csv(path)
    cells = pd.read_csv(path, dtype=str, keep_default_na=False)
    for column in _ID_COLUMNS + _NAME_COLUMNS:
        if column not in results.columns:
            continue
        if column == "correct" and "selected" not in results.columns:
            continue  # a staircase: true or false, not an id
        text = cells[column].where(cells[column] != "")
        if column in _NAME_COLUMNS and _is_number_column(
                results[column], text):
            continue
        # by position: a file with an index column has equal, but not
        # equally typed, row labels in the two tables
        results[column] = text.array
    return results


def _is_number_column(values: pd.Series, text: pd.Series) -> bool:
    """Are ``values`` numbers that say the same as their CSV cells ``text``?

    They do not if a cell is a name for pandas' missing value (``NA``), if
    a cell has a leading zero or plus sign, which no saved number has, or if
    two different cells are the same number (``1`` and ``1.0``).
    """
    return (pd.api.types.is_numeric_dtype(values)
            and not pd.api.types.is_bool_dtype(values)
            and values.count() == text.count()
            and values.nunique() == text.nunique()
            and not text.dropna().str.match(r"\+|-?0\d").any())


def _sorted_ids(ids: Iterable) -> list[str]:
    """Return the different ids as text, in the order to show them.

    Ids that are all numbers are in numeric order (1, 2, 10), any others in
    text order. Missing ids are left out.
    """
    texts = sorted({str(value) for value in ids if not pd.isna(value)})
    numbers = {}
    for text in texts:
        try:
            numbers[text] = float(text)
        except ValueError:
            return texts
        # "nan", "inf" and "1_10" are names, but float() reads them
        if not math.isfinite(numbers[text]) or "_" in text:
            return texts
    return sorted(texts, key=numbers.get)


def _load(results: Results) -> pd.DataFrame:
    """Return the results as a DataFrame, reading a CSV path if given one.

    The one place that reads a results CSV; :func:`_read_csv` says how it
    keeps the ids.

    A ``ResultsAutosaver`` reserves its file at construction, so a run that
    stopped before the first trial leaves a file with no content; that raises
    a ``ValueError`` saying so, not pandas' ``EmptyDataError``.
    """
    if isinstance(results, pd.DataFrame):
        return results
    path = Path(results)
    if not path.exists():
        raise FileNotFoundError(f"results file not found: {path}")
    try:
        return _read_csv(path)
    except pd.errors.EmptyDataError:
        raise ValueError(
            f"the results file {path} is empty: the run stopped before the "
            "first trial") from None


def _require(results: pd.DataFrame, *columns: str) -> None:
    missing = [column for column in columns if column not in results.columns]
    if missing:
        raise ValueError(
            "results must contain the column(s) "
            + ", ".join(repr(column) for column in missing))


# The cell values a correctness column may hold, after ``str(...).lower()``.
# A spreadsheet in another language writes other words (``WAHR``, ``VRAI``),
# and ``yes``/``no`` is ambiguous: those are refused, never guessed.
_TRUE_TEXT = frozenset({"true", "1", "1.0"})
_FALSE_TEXT = frozenset({"false", "0", "0.0"})


def _parse_bool(values: pd.Series, column: str) -> pd.Series:
    """Map a correctness column to real booleans through a fixed table.

    Accepted are real booleans, the text ``True``/``False`` in any case,
    and ``1``/``0`` as number or text. A missing value counts as ``False``.
    Any other value raises a ``ValueError`` that names it, so a CSV edited
    in a spreadsheet cannot be counted as all correct without a word.
    """
    bad: list = []

    def convert(value) -> bool:
        if isinstance(value, (bool, np.bool_)):
            return bool(value)
        if value is None or (not isinstance(value, str) and pd.isna(value)):
            return False
        if isinstance(value, (int, float, np.integer, np.floating)):
            if value in (0, 1):
                return bool(value)
        elif isinstance(value, str):
            text = value.strip().lower()
            if text in _TRUE_TEXT:
                return True
            if text in _FALSE_TEXT:
                return False
        if value not in bad:
            bad.append(value)
        return False

    parsed = values.map(convert).astype(bool)
    if bad:
        shown = ", ".join(repr(value) for value in bad[:5])
        more = f" and {len(bad) - 5} more" if len(bad) > 5 else ""
        raise ValueError(
            f"column {column!r} holds values that are not true or false: "
            f"{shown}{more}. Accepted are True/False (in any case), 1/0 "
            "and empty cells (counted as incorrect).")
    return parsed


def _id_text(value) -> Optional[str]:
    """Return a stimulus or answer id as text, ``None`` when it is missing.

    A whole float becomes an integer first, also when a CSV gives it as text,
    because pandas turns a column of integer ids with a missing one into
    floats (``2.0``) while the other column keeps integers (``2``).
    """
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return None
    if isinstance(value, (float, np.floating)) and float(value).is_integer():
        return str(int(value))
    text = str(value)
    return text[:-2] if re.fullmatch(r"-?(0|[1-9]\d*)\.0", text) else text


def _correctness(results: pd.DataFrame) -> pd.Series:
    """Return one boolean per trial: was the answer correct?

    The column ``correct_bool`` is used when the results have it. ABX and
    N-AFC results without it (``correct`` and ``selected`` hold the correct
    and the given answer) are scored as ``selected == correct``; a missing
    answer is incorrect. Staircase results without it (``correct`` is
    already true or false) use ``correct``.
    """
    if "correct_bool" in results.columns:
        return _parse_bool(results["correct_bool"], "correct_bool")
    if "correct" in results.columns and "selected" in results.columns:
        selected = results["selected"].map(_id_text)
        correct = results["correct"].map(_id_text)
        return (selected.notna() & (selected == correct)).astype(bool)
    if "correct" in results.columns:
        return _parse_bool(results["correct"], "correct")
    raise ValueError(
        "results must contain the column 'correct_bool', or the columns "
        "'correct' and 'selected'")


def abx_summary(
    results: Results,
    group_col: str = "section_name",
    ci: float = 0.95,
) -> pd.DataFrame:
    """Percent correct of an ABX test, per pair and overall.

    Parameters
    ----------
    results : pandas.DataFrame, str or Path
        The results of :func:`whispy.run_abx`, or the path of their CSV.
        They need the column ``correct_bool`` (``True``/``False`` in any
        case, ``1``/``0``, or empty for incorrect; any other value raises
        a ``ValueError``), or else the columns ``correct`` and ``selected``,
        which are then compared.
    group_col : str, optional
        The column that names the pair of a trial. The default is
        ``'section_name'``. If the results do not have it, the table has
        only the ``'overall'`` row.
    ci : float, optional
        The confidence level of the interval. The default is ``0.95``.

    Returns
    -------
    summary : pandas.DataFrame
        One row per pair (sorted by name, or in numeric order if every
        name is a number) and a last row ``'overall'``, with the columns
        ``n`` (trials), ``n_correct``, ``percent_correct`` and
        ``ci_low``/``ci_high``, the Wilson confidence interval of
        ``percent_correct`` in percent. Chance is 50 %: a pair whose
        interval lies above 50 was discriminated.
    """
    results = _load(results)
    correct = _correctness(results)

    def row(values: pd.Series) -> dict:
        n = int(len(values))
        n_correct = int(values.sum())
        p = n_correct / n if n else float("nan")
        lower, upper = wilson_interval(p, n, ci)
        return {
            "n": n,
            "n_correct": n_correct,
            "percent_correct": round(p * 100, 1),
            "ci_low": round(lower * 100, 1),
            "ci_high": round(upper * 100, 1),
        }

    rows = {}
    if group_col in results.columns:
        groups = dict(iter(correct.groupby(results[group_col].astype(str))))
        rows = {name: row(groups[name]) for name in _sorted_ids(groups)}
    summary = pd.DataFrame.from_dict(rows, orient="index", columns=[
        "n", "n_correct", "percent_correct", "ci_low", "ci_high"])
    overall = pd.DataFrame([row(correct)], index=["overall"])
    summary = pd.concat([summary.astype(overall.dtypes), overall])
    summary.index.name = group_col
    return summary


def scale_test_summary(results: Results) -> pd.DataFrame:
    """Mean answer of a scale test, as a stimulus x question table.

    Parameters
    ----------
    results : pandas.DataFrame, str or Path
        The results of :func:`whispy.run_scale_test`, or the path of their
        CSV. They need the columns ``stimulus``, ``question`` and ``answer``.

    Returns
    -------
    summary : pandas.DataFrame
        One row per stimulus and one column per question (both sorted by
        name, or in numeric order if every name is a number), holding the
        mean answer rounded to one decimal. With one presentation per
        stimulus that is the given answer. An answer that is not a number
        counts as missing.
    """
    results = _load(results)
    _require(results, "stimulus", "question", "answer")
    answers = results.assign(
        answer=pd.to_numeric(results["answer"], errors="coerce"),
        stimulus=results["stimulus"].astype(str),
        question=results["question"].astype(str))
    summary = answers.pivot_table(
        index="stimulus", columns="question", values="answer",
        aggfunc="mean", dropna=False)
    return summary.reindex(
        index=_sorted_ids(summary.index),
        columns=_sorted_ids(summary.columns)).round(1)
