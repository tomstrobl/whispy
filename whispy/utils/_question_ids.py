"""The id rule of the scale-testing questions, without a GUI dependency.

:class:`whispy.ui.ScaleTest` keeps one answer per question id, and
:func:`whispy.scale_test_screens` checks the ids at load time, so both use
this one rule.
"""
from __future__ import annotations

from typing import Any, List


def question_ids(questions: Any) -> List[str]:
    """Return the id of each question as ``ScaleTest`` reads it.

    A question without ``id`` gets ``q<n>``, ``n`` being its 1-based position
    in the list. Entries that are not a mapping are skipped, as ``ScaleTest``
    skips them.
    """
    if not isinstance(questions, list):
        return []
    return [
        str(question.get("id", f"q{index}"))
        for index, question in enumerate(questions, start=1)
        if isinstance(question, dict)
    ]


def check_unique_question_ids(questions: Any, where: str = "questions") -> None:
    """Raise a ``ValueError`` naming every id that is in ``questions`` twice.

    Two questions with one id would share one answer, so the participant
    would answer one of them and the results would show that answer twice.
    """
    seen = set()
    repeated = []
    for qid in question_ids(questions):
        if qid in seen and qid not in repeated:
            repeated.append(qid)
        seen.add(qid)
    if repeated:
        names = ", ".join(f"'{qid}'" for qid in repeated)
        raise ValueError(
            f"Every question in `{where}` needs its own `id`; "
            f"repeated: {names}. A question without `id` is called "
            "q<n> after its position in the list.")
