"""Short numeric summaries of results, as tables for a notebook to show."""
from __future__ import annotations

from pathlib import Path
from statistics import NormalDist
from typing import Union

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


def _load(results: Results) -> pd.DataFrame:
    """Return the results as a DataFrame, reading a CSV path if given one."""
    if isinstance(results, pd.DataFrame):
        return results
    path = Path(results)
    if not path.exists():
        raise FileNotFoundError(f"results file not found: {path}")
    return pd.read_csv(path)


def _require(results: pd.DataFrame, *columns: str) -> None:
    missing = [column for column in columns if column not in results.columns]
    if missing:
        raise ValueError(
            "results must contain the column(s) "
            + ", ".join(repr(column) for column in missing))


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
        They need the column ``correct_bool``.
    group_col : str, optional
        The column that names the pair of a trial. The default is
        ``'section_name'``. If the results do not have it, the table has
        only the ``'overall'`` row.
    ci : float, optional
        The confidence level of the interval. The default is ``0.95``.

    Returns
    -------
    summary : pandas.DataFrame
        One row per pair (sorted by name) and a last row ``'overall'``,
        with the columns ``n`` (trials), ``n_correct``, ``percent_correct``
        and ``ci_low``/``ci_high``, the Wilson confidence interval of
        ``percent_correct`` in percent. Chance is 50 %: a pair whose
        interval lies above 50 was discriminated.
    """
    results = _load(results)
    _require(results, "correct_bool")
    correct = results["correct_bool"].fillna(False).astype(bool)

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
        for name, values in correct.groupby(results[group_col].astype(str)):
            rows[name] = row(values)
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
        name), holding the mean answer rounded to one decimal. With one
        presentation per stimulus that is the given answer. An answer that
        is not a number counts as missing.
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
    return summary.round(1)
