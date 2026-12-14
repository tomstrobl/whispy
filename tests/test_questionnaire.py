"""Headless tests for the Questionnaire UI and its `depends_on` visibility rules."""
import pytest
from PyQt6.QtTest import QTest

from whispy.ui import Questionnaire
from whispy.ui.base import ensure_qapplication
from whispy.ui.questionnaire import _dependency_satisfied
from whispy.utils import read_config


@pytest.fixture
def make_questionnaire(configs):
    """Build a non-blocking Questionnaire from inline questions; close it afterwards."""
    ensure_qapplication()
    base_ui = read_config(str(configs / "questionnaires" / "questionnaire.yml"))["ui"]
    built = []

    def _make(questions):
        cfg = {
            "ui": dict(base_ui),
            "questionnaire": [{"section": "s", "prompt": "S", "questions": questions}],
        }
        q = Questionnaire(questionnaire=cfg, blocking=False)
        built.append(q)
        return q

    yield _make
    for q in built:
        q._allow_close = True
        q.close()


def _widgets(q):
    return {e.widget.question_id: e.widget for e in q.main._entries}


def _numeric_controller(depends_value):
    return [
        {"question": "n", "prompt": "N", "type": "numeric"},
        {"question": "d", "prompt": "D", "type": "text", "required": True,
         "depends_on": {"question": "n", "value": depends_value}},
    ]


@pytest.mark.parametrize("depends_value", [2, "2", 2.0, "2.0"])
def test_numeric_controller_shows_dependent_for_integer_value(make_questionnaire, pump, depends_value):
    q = make_questionnaire(_numeric_controller(depends_value))
    w = _widgets(q)
    assert not w["d"].is_active()

    QTest.keyClicks(w["n"].input, "2")
    pump()

    assert w["n"].get_answer() == 2.0
    assert w["d"].is_active()


def test_numeric_controller_other_value_keeps_dependent_hidden(make_questionnaire, pump):
    q = make_questionnaire(_numeric_controller(2))
    w = _widgets(q)

    QTest.keyClicks(w["n"].input, "3")
    pump()

    assert not w["d"].is_active()
    assert q.main.get_missing_required_labels() == []


def test_numeric_dependent_answer_is_saved_and_gated(make_questionnaire, pump):
    q = make_questionnaire(_numeric_controller(2))
    w = _widgets(q)
    QTest.keyClicks(w["n"].input, "2")
    pump()

    # The shown required dependent is not answered yet: the gate holds.
    missing = q.main.get_missing_required_labels()
    assert len(missing) == 1 and missing[0].endswith("D")

    QTest.keyClicks(w["d"].input, "because")
    pump()
    assert q.main.get_missing_required_labels() == []

    answers = q.get_results().set_index("question")["answer"]
    assert answers["n"] == 2.0
    assert answers["d"] == "because"


def test_choice_comparison_stays_case_insensitive():
    assert _dependency_satisfied("Yes", ["yes"])
    assert _dependency_satisfied(["A", "b"], ["B"])
    assert not _dependency_satisfied("No", ["yes"])


def test_numeric_comparison_is_by_value():
    assert _dependency_satisfied(2.0, ["2"])
    assert _dependency_satisfied(1.5, ["1,5"])
    assert not _dependency_satisfied(2.5, ["2"])
    assert not _dependency_satisfied(2.0, ["two"])
    assert not _dependency_satisfied(None, ["2"])
