"""Headless tests of the questionnaire's gate, `depends_on` and hidden answers.

The questionnaire decides what is saved for every participant (the consent
questionnaire also gives the participant id), so these tests drive a small
inline config through the private handlers: the required-answer gate before
Continue, a required question hidden by `depends_on`, a dependent on a
`single_choice` controller, and the `None` answer of a hidden question.
"""
import pandas
import pytest

from whispy.ui import Questionnaire


def _config():
    # Every `ui:` key that Questionnaire indexes directly (see CLAUDE.md).
    return {
        "ui": {
            "window_size": [800, 600],
            "questionnaire_size": [90, 90],
            "enumerate": False,
            "question_spacing": 14,
            "section_spacing": 20,
            "width_numeric_response": 10,
            "width_text_response": 30,
            "text_box_number_of_lines": 3,
            "section_fontsize": 16,
            "question_fontsize": 12,
        },
        "questionnaire": [
            {
                "section": "about_you",
                "prompt": "About you",
                "questions": [
                    {"question": "hearing_loss", "prompt": "Hearing loss?",
                     "type": "single_choice", "options": ["yes", "no"],
                     "required": True},
                    {"question": "hearing_details", "prompt": "Which ear?",
                     "type": "single_choice", "options": ["left", "right"],
                     "required": True,
                     "depends_on": {"question": "hearing_loss", "value": "yes"}},
                    {"question": "comment", "prompt": "Any comment?",
                     "type": "text", "required": False},
                ],
            },
        ],
    }


@pytest.fixture
def make_questionnaire(pump):
    made = []

    def _make():
        q = Questionnaire(questionnaire=_config(), blocking=False)
        calls = []
        q.unblock = lambda: calls.append(True)  # records a passed gate
        pump()
        made.append(q)
        return q, calls

    yield _make
    for q in made:
        hint = q._continue_info_window
        if hint is not None:
            hint._allow_close = True
            hint.close()
        q._allow_close = True
        q.close()
    pump()


def _widget(q, question_id):
    return next(e.widget for e in q.main._entries
                if e.widget.question_id == question_id)


def _choose(q, question_id, option, pump):
    widget = _widget(q, question_id)
    next(b for b in widget._buttons if b.text() == option).click()
    pump()


def _submit(q, pump):
    q._on_continue_clicked()
    pump()


def _hint_is_open(q):
    hint = q._continue_info_window
    return hint is not None and hint.isVisible()


def _answers(q):
    results = q.get_results()
    return dict(zip(results["question"], results["answer"]))


def test_gate_refuses_a_missing_required_answer(make_questionnaire, pump):
    q, calls = make_questionnaire()
    _submit(q, pump)
    assert calls == []
    assert _hint_is_open(q)
    assert q.main.get_missing_required_labels() == ["Hearing loss?"]


def test_hidden_required_dependent_does_not_block(make_questionnaire, pump):
    q, calls = make_questionnaire()
    assert not _widget(q, "hearing_details").is_active()

    _choose(q, "hearing_loss", "no", pump)
    _submit(q, pump)

    assert calls == [True]
    assert not _hint_is_open(q)


def test_dependent_appears_only_for_the_matching_option(make_questionnaire, pump):
    q, calls = make_questionnaire()
    details = _widget(q, "hearing_details")

    _choose(q, "hearing_loss", "no", pump)
    assert not details.is_active()

    _choose(q, "hearing_loss", "yes", pump)
    assert details.is_active()

    # Shown and required now, so the gate waits for it.
    _submit(q, pump)
    assert calls == []
    assert q.main.get_missing_required_labels() == ["Which ear?"]

    _choose(q, "hearing_details", "left", pump)
    _submit(q, pump)
    assert calls == [True]


def test_answered_then_hidden_question_gives_none(make_questionnaire, pump):
    q, _ = make_questionnaire()
    _choose(q, "hearing_loss", "yes", pump)
    _choose(q, "hearing_details", "right", pump)
    assert _answers(q)["hearing_details"] == "right"

    _choose(q, "hearing_loss", "no", pump)

    answers = _answers(q)
    assert answers["hearing_loss"] == "no"
    # The row holds None; pandas shows it as a missing value (NaN).
    assert pandas.isna(answers["hearing_details"])
