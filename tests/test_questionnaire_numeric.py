"""A numeric question stores the number the participant typed and sees.

The field's validator and the stored answer read the text with one rule:
the system locale first (``1.000`` is 1000 on a German system), then ``.``
or a single ``,`` as the decimal point, so ``1.5`` and ``1,5`` are 1.5
everywhere. Text the field accepts is exactly text that counts as answered.
"""
import pytest
from PyQt6.QtCore import QLocale
from PyQt6.QtTest import QTest

from whispy.ui import Questionnaire
from whispy.utils import read_config

# typed text -> stored number (None: refused, the question is not answered)
EXPECTED = {
    "de_DE": {
        "1,000": 1.0,
        "1.000": 1000.0,
        "1,5": 1.5,
        "1.5": 1.5,
        "12.345,6": 12345.6,
        "12,345.6": 12345.6,
    },
    "en_US": {
        "1,000": 1000.0,
        "1.000": 1.0,
        "1,5": 1.5,
        "1.5": 1.5,
        "12.345,6": None,
        "12,345.6": 12345.6,
    },
}


@pytest.fixture
def system_locale():
    """Set the default ``QLocale`` (as the system would) and restore it."""
    previous = QLocale()

    def _set(name):
        QLocale.setDefault(QLocale(name))

    yield _set
    QLocale.setDefault(previous)


@pytest.fixture
def numeric_question(configs):
    """Build a questionnaire with one required numeric question; return its widget."""
    built = []
    base = read_config(str(configs / "questionnaires" / "questionnaire.yml"))

    def _make():
        cfg = {
            "ui": dict(base["ui"]),
            "questionnaire": [{
                "section": "s",
                "prompt": "S",
                "questions": [{"question": "n", "prompt": "N", "type": "numeric", "required": True}],
            }],
        }
        q = Questionnaire(questionnaire=cfg, blocking=False)
        built.append(q)
        return q, q.main._entries[0].widget

    yield _make
    for q in built:
        q._allow_close = True
        q.close()


@pytest.mark.parametrize("locale_name", sorted(EXPECTED))
@pytest.mark.parametrize("typed", list(EXPECTED["de_DE"]))
def test_typed_number_is_the_stored_number(system_locale, numeric_question, locale_name, typed):
    system_locale(locale_name)
    q, widget = numeric_question()
    QTest.keyClicks(widget.input, typed)
    expected = EXPECTED[locale_name][typed]

    assert widget.input.text() == typed  # the field shows what was typed
    assert widget.input.hasAcceptableInput() is widget.is_answered()
    if expected is None:
        assert widget.get_answer() is None
        assert not widget.is_answered()
    else:
        assert widget.get_answer() == pytest.approx(expected)
        assert widget.is_answered()
        assert q.get_results()["answer"].iloc[0] == pytest.approx(expected)


@pytest.mark.parametrize("locale_name", sorted(EXPECTED))
def test_letters_and_spaces_are_refused_while_typing(system_locale, numeric_question, locale_name):
    system_locale(locale_name)
    _, widget = numeric_question()
    QTest.keyClicks(widget.input, "1a2 e3")
    assert widget.input.text() == "123"
    assert widget.get_answer() == 123.0


@pytest.mark.parametrize("locale_name", sorted(EXPECTED))
def test_unfinished_number_counts_as_not_answered(system_locale, numeric_question, locale_name):
    system_locale(locale_name)
    _, widget = numeric_question()
    for typed in ("-", "+", ",", "."):
        widget.input.clear()
        QTest.keyClicks(widget.input, typed)
        assert widget.input.text() == typed
        assert not widget.is_answered()
        assert not widget.input.hasAcceptableInput()
    widget.input.clear()
    QTest.keyClicks(widget.input, "-2,5")
    assert widget.get_answer() == -2.5
    assert widget.input.hasAcceptableInput()
