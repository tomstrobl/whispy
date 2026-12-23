"""Helpers for naming and saving experiment result files.

Result CSVs always carry a timestamp and, when available, a participant id:

- ``{name}_{participant}_{timestamp}.csv`` when a participant id is given.
- ``{name}_{NNNN}_{timestamp}.csv`` otherwise, with the smallest 4-digit
  fallback number not yet used for ``name`` (see :func:`_next_number`).

The participant id window (:class:`whispy.ui.ParticipantID`) gives an anonymous
id. When several experiment blocks live in one notebook, keep that id in a
``participant_id`` variable and pass it to each :func:`save_results` call so all
of a participant's files share it. There is deliberately no cross-notebook state
file — the id is just an in-memory value.

A questionnaire that asks the ``pid_1..pid_4`` questions itself can build the
same kind of id with :func:`participant_id_from_consent`.
"""

from __future__ import annotations

import os
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Optional, Sequence

import pandas as pd

# Question ids that a questionnaire can use to build the anonymous id.
_DEFAULT_PID_FIELDS = ("pid_1", "pid_2", "pid_3", "pid_4")


def _sanitize(text: object) -> str:
    """Make a string safe to embed in a file name.

    Letters and digits of every language stay, also ``.``, ``_`` and ``-``;
    anything else, such as a space or a slash, becomes ``_``. A letter such
    as ``Ö`` can also be typed as ``O`` with a combining mark: both give the
    same file name.
    """
    def keep(char: str) -> bool:
        # category M: the marks of a letter that has no single character
        return (char.isalnum() or char in "._-"
                or unicodedata.category(char).startswith("M"))

    composed = unicodedata.normalize("NFC", str(text).strip())
    cleaned = "".join(char if keep(char) else " " for char in composed)
    return re.sub(" +", "_", cleaned).strip("_") or "unknown"


def participant_id_from_consent(
    results: pd.DataFrame,
    fields: Sequence[str] = _DEFAULT_PID_FIELDS,
    separator: str = "",
) -> Optional[str]:
    """Build the participant id from the results of a questionnaire.

    The shipped notebooks take the id from the :class:`whispy.ui.ParticipantID`
    window. Use this function when a questionnaire of your own asks for the
    parts of the id.

    Concatenates the answers of the ``fields`` questions (default
    ``pid_1..pid_4``) in order. Returns ``None`` if the results do not contain
    all of those questions (e.g. a different questionnaire was run, or a field is
    blank), so it is safe to call on any questionnaire result.

    A missing value (``None``, or ``NaN`` as a blank field comes back from
    ``pd.read_csv``) counts as blank. A numeric answer with an integral value
    is written without a decimal part, so a numeric field answered ``7``
    gives ``"7"``, not ``"7.0"``. Text answers are used as typed.
    """
    if not isinstance(results, pd.DataFrame) or "question" not in results.columns:
        return None
    answers_by_question = dict(zip(results["question"], results["answer"]))
    parts = []
    for field in fields:
        part = _id_part(answers_by_question.get(field))
        if part is None:
            return None
        parts.append(part)
    return separator.join(parts)


def _id_part(value: object) -> Optional[str]:
    """One answer as text for the participant id, or ``None`` when blank."""
    if value is None or (pd.api.types.is_scalar(value)
                         and not isinstance(value, str) and pd.isna(value)):
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value).strip()
    return text or None


def _next_number(results_dir: Path, name: str) -> str:
    """Smallest free index for the ``{name}_{NNNN}_...`` fallback, as 4 digits.

    Only ``{name}_{NNNN}_{YYYYMMDD}_{HHMMSS}.csv``, with an optional ``_{n}``
    clash suffix from :func:`_unique_path`, counts as a fallback file. So
    another experiment whose name extends this one (``{name}_2_0001_...``)
    is not counted.

    The index is the smallest number not yet taken, not the highest plus
    one: a participant id made of 4 digits (``0412``, from four one-digit
    ``pid_*`` answers) gives a file of the same shape, and it must not move
    the numbers of the participants without an id, nor (as ``9999``) use up
    the range. Raises only when all of ``0001``..``9999`` are taken.
    """
    pattern = re.compile(
        rf"^{re.escape(name)}_(\d{{4}})_\d{{8}}_\d{{6}}(?:_\d+)?\.csv$",
        re.ASCII)
    used = {int(m.group(1)) for f in results_dir.glob(f"{name}_*.csv")
            if (m := pattern.match(f.name))}
    nxt = next((n for n in range(1, 10000) if n not in used), None)
    if nxt is None:
        raise ValueError(
            f"every fallback index for '{name}' (0001..9999) is taken; "
            "use a participant id or clear old result files")
    return f"{nxt:04d}"


def _unique_path(results_dir: Path, stem: str) -> Path:
    """A ``{stem}.csv`` path that does not exist yet (append _2, _3, ...)."""
    path = results_dir / f"{stem}.csv"
    counter = 2
    while path.exists():
        path = results_dir / f"{stem}_{counter}.csv"
        counter += 1
    return path


def _resolve_results_path(
    name: str,
    results_dir: str,
    participant_id: Optional[str],
) -> Path:
    """Resolve the result-CSV path shared by every saving entry point.

    The file name always carries a ``{timestamp}``:

    - With a ``participant_id``: ``{name}_{participant}_{timestamp}.csv``.
    - Without one: a fallback number, ``{name}_{NNNN}_{timestamp}.csv``
      (``0001``, ``0002``, ...; the smallest one not yet used).

    Existing files are never overwritten (a numeric suffix is appended).
    """
    folder = Path(results_dir)
    folder.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if participant_id:
        stem = f"{name}_{_sanitize(participant_id)}_{timestamp}"
    else:
        stem = f"{name}_{_next_number(folder, name)}_{timestamp}"

    return _unique_path(folder, stem)


def save_results(
    results: pd.DataFrame,
    name: str,
    results_dir: str = "results",
    participant_id: Optional[str] = None,
) -> Path:
    """Save a results table to a CSV and return its path.

    See :func:`_resolve_results_path` for the naming scheme (timestamp plus
    participant id or fallback number; existing files are never overwritten).
    For crash-safe incremental saving during a run loop use
    :class:`ResultsAutosaver` instead.
    """
    path = _resolve_results_path(name, results_dir, participant_id)
    results.to_csv(path, index=False)
    return path


class ResultsAutosaver:
    """Crash-safe incremental saving of a running results table.

    Construct once right before a run loop and call :meth:`save` with the
    accumulated results after every trial. Each call rewrites one stable CSV
    atomically (written to a temp file first, then moved into place), so an
    interrupted run — however the kernel dies — leaves a complete, readable
    file holding every finished trial; at most the trial in progress is lost.

    The target ``path`` is resolved once at construction with the same naming
    scheme as :func:`save_results` (and reserved immediately, so a competing
    construction cannot claim it) and simply *is* the run's results file:
    after the loop there is nothing left to save. Re-running the loop cell
    constructs a new autosaver and therefore starts a new file, never
    touching an earlier run's data.
    """

    def __init__(
        self,
        name: str,
        results_dir: str = "results",
        participant_id: Optional[str] = None,
    ) -> None:
        self.path = _resolve_results_path(name, results_dir, participant_id)
        self.path.touch()

    def save(self, results: pd.DataFrame) -> Path:
        """Atomically (re)write the accumulated results; returns the path."""
        if not isinstance(results, pd.DataFrame) or results.empty:
            return self.path  # nothing to persist yet — failsafe mid-loop
        tmp = self.path.with_name(self.path.name + ".tmp")
        results.to_csv(tmp, index=False)
        os.replace(tmp, self.path)
        return self.path


