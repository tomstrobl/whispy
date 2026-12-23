"""Headless tests for the ParticipantID window and its config check."""
import pytest
from PyQt6.QtWidgets import QApplication

from whispy.ui import ExperimentHost, ParticipantID, check_participant_id
from whispy.ui.base import ensure_qapplication
from whispy.utils import read_config

MESSAGE = "Each field needs exactly one character"


@pytest.fixture
def make_window(pump):
    """Build a non-blocking ParticipantID window; close it afterwards."""
    ensure_qapplication()
    built = []

    def _make(config=None, **kwargs):
        window = ParticipantID(participant_id_config=config, blocking=False,
                               **kwargs)
        built.append(window)
        pump()
        return window

    yield _make
    for window in built:
        if window._info_window is not None:
            window._info_window._allow_close = True
            window._info_window.close()
        window.close()


def answer(window, *texts):
    for field, text in zip(window._inputs, texts):
        field.setText(text)
    window._on_submit_clicked()
    QApplication.processEvents()


def test_the_shipped_config_gives_four_fields(make_window):
    window = make_window()
    assert len(window._inputs) == 4
    assert window.get_id() is None
    assert not window.released


def test_four_valid_answers_give_the_id(make_window):
    window = make_window()
    answer(window, "H", "P", "o", "1")
    assert window.get_id() == "HPo1"
    assert window.released
    assert window._info_window is None


def test_the_answers_are_stripped_and_a_letter_may_be_an_umlaut(make_window):
    window = make_window()
    answer(window, " Ä ", "p", "ß", "0")
    assert window.get_id() == "Äpß0"


@pytest.mark.parametrize("texts", [
    ("H", "P", "o", ""),          # an empty field
    ("Hanna", "P", "o", "1"),     # a full name in place of one letter
    ("H", "P", "o", "x"),         # a letter in place of the digit
    ("1", "P", "o", "1"),         # a digit in place of a letter
    ("H", "P", "o", "31"),        # two digits
])
def test_a_wrong_answer_gives_no_id_and_shows_the_hint(make_window, texts):
    window = make_window()
    answer(window, *texts)
    assert window.get_id() is None
    assert not window.released
    assert window._info_window is not None
    assert MESSAGE in window._info_window._formatted_text


def test_the_hint_opens_on_the_window_screen(make_window):
    window = make_window()
    answer(window, "", "", "", "")
    assert window._info_window._screen_of is window


def test_a_second_try_with_valid_answers_gives_the_id(make_window):
    window = make_window()
    answer(window, "Hanna", "P", "o", "1")
    assert window.get_id() is None
    answer(window, "H", "P", "o", "1")
    assert window.get_id() == "HPo1"
    assert window.released


def test_in_a_host_the_window_stays_open_after_the_id(make_window, pump):
    ensure_qapplication()
    host = ExperimentHost()
    pump()
    try:
        window = make_window(parent=host)
        assert host.centralWidget() is not None
        answer(window, "H", "P", "o", "1")
        assert window.get_id() == "HPo1"
        assert window.released
        assert host.isVisible()
    finally:
        host._allow_close = True
        host.close()


def test_a_standalone_window_closes_after_the_id(make_window):
    window = make_window()
    assert window.isVisible()
    answer(window, "H", "P", "o", "1")
    assert not window.isVisible()


def test_without_fields_there_is_one_field_with_the_overall_pattern(make_window):
    config = {"ui": {"prompt": "Your id", "pattern": r"^P\d{3}$",
                     "invalid_hint": "Use P and three digits."}}
    window = make_window(config)
    assert len(window._inputs) == 1
    answer(window, "P12")
    assert window.get_id() is None
    assert "Use P and three digits." in window._info_window._formatted_text
    answer(window, "P123")
    assert window.get_id() == "P123"


def test_the_separator_joins_the_parts(make_window):
    config = {"ui": {"separator": "-",
                     "fields": [{"prompt": "a"}, {"prompt": "b"}]}}
    window = make_window(config)
    answer(window, "x", "y")
    assert window.get_id() == "x-y"


def test_debug_skips_the_validation(make_window):
    window = make_window(debug=True)
    answer(window, "Hanna", "", "", "")
    assert window.get_id() == "Hanna"


def test_a_broken_pattern_does_not_stop_the_participant(make_window):
    config = {"ui": {"fields": [{"prompt": "a", "pattern": "["}]}}
    window = make_window(config)
    answer(window, "x")
    assert window.get_id() == "x"


# ------------------------------------------------------ check_participant_id
def test_the_shipped_config_passes(configs):
    check_participant_id()
    check_participant_id(configs / "participant_id.yml")
    check_participant_id(read_config(configs / "participant_id.yml"))


def test_a_config_without_a_ui_block_passes():
    check_participant_id({})


def test_a_broken_pattern_is_refused_by_place():
    config = {"ui": {"fields": [{"prompt": "a", "pattern": "^[a-z]$"},
                                {"prompt": "b", "pattern": "["}]}}
    with pytest.raises(ValueError, match="entry 2: `pattern` is not a valid"):
        check_participant_id(config)


def test_a_broken_overall_pattern_is_refused():
    with pytest.raises(ValueError, match="`ui: pattern` is not a valid"):
        check_participant_id({"ui": {"pattern": "("}})


def test_fields_that_are_not_a_list_are_refused():
    with pytest.raises(ValueError, match="`ui: fields` must be a list"):
        check_participant_id({"ui": {"fields": "abc"}})


def test_every_problem_is_listed_in_one_error():
    config = {"ui": {"fields": [{"pattern": "["}, "no mapping"]}}
    with pytest.raises(ValueError) as error:
        check_participant_id(config)
    text = str(error.value)
    assert "entry 1: `pattern` is not a valid" in text
    assert "entry 2: must be a mapping" in text


def test_a_ui_block_that_is_not_a_mapping_is_refused():
    with pytest.raises(ValueError, match="`ui:` must be a mapping"):
        check_participant_id({"ui": ["a"]})


def test_a_config_that_is_not_a_mapping_is_refused():
    with pytest.raises(ValueError, match="must be a mapping"):
        check_participant_id(["a"])
