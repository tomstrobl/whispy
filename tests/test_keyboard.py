"""Offscreen tests: a participant can answer every test with keys alone.

Each test UI owns an application-level key filter while its trial runs. The
tests send real key events through the application (not to the private
handlers), check that a key does what the matching click does, and check
that a finished trial no longer gets keys when the next trial shares the
host window.
"""
import pytest
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QApplication

import whispy
from whispy.ui import ABX, DragAndDropMUSHRA, ExperimentHost, NAFC, ScaleTest
from whispy.utils import read_config

Key = Qt.Key
META = {"task": "t", "block": 0, "section": 0, "trial_id": 1,
        "block_name": "b", "section_name": "s"}


@pytest.fixture
def host(pump):
    h = ExperimentHost()
    pump()
    yield h
    # close whatever a test left open (hosts, hint windows), so no window
    # and no key filter lives on into the next test
    for widget in QApplication.topLevelWidgets():
        if widget.isVisible():
            widget._allow_close = True
            widget.close()
    pump()


@pytest.fixture
def press(pump):
    """Send one key press and release through the application."""

    def _press(key, target):
        for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            QApplication.sendEvent(
                target, QKeyEvent(kind, key, Qt.KeyboardModifier.NoModifier))
        pump()

    return _press


@pytest.fixture
def hold(pump):
    """Hold a key down: one press, 14 auto-repeats (about 0.5 s), a release."""

    def _hold(key, target, repeats=14):
        def send(kind, autorep=False):
            QApplication.sendEvent(target, QKeyEvent(
                kind, key, Qt.KeyboardModifier.NoModifier, "", autorep))

        send(QEvent.Type.KeyPress)
        for _ in range(repeats):
            send(QEvent.Type.KeyPress, autorep=True)
        send(QEvent.Type.KeyRelease)
        pump()

    return _hold


def click_twin(make):
    """The same trial in its own window, to be driven by the click handlers.

    Its key filter is removed at once: the newest trial owns the keys, so it
    would take them away from the trial under test.
    """
    twin, handler = make()
    twin._remove_key_handling()
    return twin, handler


def hint_is_open(ui):
    window = ui._popup
    return window is not None and window.isVisible()


# -------------------------------------------------------------------- N-AFC
@pytest.fixture
def make_nafc(pump, configs, stub_handler_cls, nafc_screen):
    def _make(**kwargs):
        handler = stub_handler_cls(["ref", "proc"])
        nafc = NAFC(screen=dict(nafc_screen), stimuli_handler=handler,
                    n_afc_config=str(configs / "staircase_n_afc.yml"),
                    blocking=False, **kwargs)
        pump()
        return nafc, handler

    return _make


def test_nafc_number_keys_play_and_select_like_a_click(host, press, make_nafc):
    nafc, handler = make_nafc(parent=host)
    clicked, clicked_handler = click_twin(make_nafc)
    clicked._choices = list(nafc._choices)  # same (shuffled) button order

    for number, key in enumerate((Key.Key_1, Key.Key_2, Key.Key_3)):
        press(key, host)
        clicked._on_choice_clicked(
            clicked._choices[number], clicked._choice_buttons[number])

        assert handler.plays == nafc._choices[:number + 1]
        assert handler.plays == clicked_handler.plays
        assert nafc._selected == clicked._selected == nafc._choices[number]
        assert nafc._selected_button is nafc._choice_buttons[number]
        assert nafc._submit_button.isEnabled()
    assert nafc._all_listened() and clicked._all_listened()
    clicked._allow_close = True
    clicked.close()


def test_nafc_keys_beyond_the_intervals_do_nothing(host, press, make_nafc):
    nafc, handler = make_nafc(parent=host)
    for key in (Key.Key_4, Key.Key_9, Key.Key_0, Key.Key_A, Key.Key_Space):
        press(key, host)
    assert handler.plays == []
    assert nafc._selected is None
    assert not nafc._submit_button.isEnabled()


def test_nafc_enter_submits_only_through_the_gates(host, press, make_nafc):
    nafc, handler = make_nafc(parent=host)

    press(Key.Key_Return, host)  # nothing selected: nothing happens
    assert nafc._rt is None and not hint_is_open(nafc)

    press(Key.Key_2, host)
    press(Key.Key_Enter, host)  # two intervals not heard: the hint opens
    assert nafc._rt is None and hint_is_open(nafc)
    assert nafc._key_filter_installed

    press(Key.Key_1, host)
    press(Key.Key_3, host)
    press(Key.Key_2, host)
    press(Key.Key_Return, host)  # the hint is still open: Enter closes it
    assert nafc._rt is None and not hint_is_open(nafc)

    stops = handler.stops
    press(Key.Key_Return, host)

    results = nafc.get_results()
    assert results["selected"].iloc[0] == nafc._choices[1]
    assert results["correct_bool"].iloc[0] == (nafc._choices[1] == "proc")
    assert results["rt"].iloc[0] >= 0
    assert handler.stops == stops + 1
    assert not nafc._key_filter_installed


def test_nafc_held_number_key_is_one_press_and_keeps_the_single_replay(
        host, hold, press, pump, configs, stub_handler_cls, nafc_screen):
    cfg = read_config(str(configs / "staircase_n_afc.yml"))
    cfg["test"].update(single_replay=True, autoplay=False)
    handler = stub_handler_cls(["ref", "proc"])
    nafc = NAFC(screen=dict(nafc_screen), stimuli_handler=handler,
                n_afc_config=cfg, blocking=False, parent=host)
    pump()

    hold(Key.Key_1, host)
    assert handler.plays == [nafc._choices[0]]
    assert nafc._play_counts[nafc._choice_buttons[0]] == 1
    assert nafc._selected == nafc._choices[0]

    press(Key.Key_1, host)  # the participant's one replay still plays
    assert handler.plays == [nafc._choices[0]] * 2
    press(Key.Key_1, host)  # and then the cap holds
    assert len(handler.plays) == 2


def test_nafc_keys_reach_only_the_current_trial_of_a_shared_host(
        host, press, make_nafc):
    first, first_handler = make_nafc(parent=host)
    for key in (Key.Key_1, Key.Key_2, Key.Key_3, Key.Key_Return):
        press(key, host)
    first_results = first.get_results()
    first_plays = list(first_handler.plays)

    second, second_handler = make_nafc(parent=host)
    assert second_handler.plays == [] and second._selected is None
    for key in (Key.Key_1, Key.Key_2, Key.Key_Return):
        press(key, host)

    # the finished trial heard and logged nothing more
    assert first_handler.plays == first_plays
    assert first.get_results().equals(first_results)
    # the current trial got each key exactly once
    assert second_handler.plays == second._choices[:2]
    assert second._selected == second._choices[1]
    assert second._rt is None  # the third interval was not heard


def test_nafc_keys_stop_when_the_window_closes(press, make_nafc, host):
    nafc, handler = make_nafc(debug=True)  # its own window, may be closed
    press(Key.Key_1, nafc)
    assert len(handler.plays) == 1

    nafc.close()
    press(Key.Key_2, host)
    assert len(handler.plays) == 1
    assert not nafc._key_filter_installed


# ---------------------------------------------------------------------- ABX
@pytest.fixture
def make_abx(pump, configs, stub_handler_cls):
    def _make(**kwargs):
        handler = stub_handler_cls(["ref", "proc"])
        abx = ABX(screen={"a": "ref", "b": "proc", "x": "proc", **META},
                  stimuli_handler=handler,
                  abx_config=str(configs / "abx.yml"), blocking=False,
                  **kwargs)
        pump()
        return abx, handler

    return _make


@pytest.mark.parametrize("keys", [
    (Key.Key_A, Key.Key_B, Key.Key_X), (Key.Key_1, Key.Key_2, Key.Key_3)])
def test_abx_letter_and_number_keys_play_like_a_click(host, press, make_abx,
                                                      keys):
    abx, handler = make_abx(parent=host)
    clicked, clicked_handler = click_twin(make_abx)

    for key, label in zip(keys, "ABX"):
        press(key, host)
        clicked._on_play_clicked(label)
        assert abx._playing_label == clicked._playing_label == label
        assert abx._played == clicked._played
    # test.shuffle_ab decides which stimulus of the pair is A
    assert handler.plays == [abx._a, abx._b, abx._x]
    assert clicked_handler.plays == [clicked._a, clicked._b, clicked._x]
    assert sorted(handler.plays) == ["proc", "proc", "ref"]
    assert abx._all_played()
    assert abx._selected_answer is None  # playing is not answering
    clicked._allow_close = True
    clicked.close()


def test_abx_arrow_keys_answer_like_a_click(host, press, make_abx):
    abx, handler = make_abx(parent=host)

    press(Key.Key_Left, host)
    assert abx._selected_answer == "A"
    assert abx._selected_answer_button is abx._answer_buttons["A"]
    assert abx._submit_button.isEnabled()

    press(Key.Key_Right, host)
    assert abx._selected_answer == "B"
    assert abx._selected_answer_button is abx._answer_buttons["B"]
    assert handler.plays == []  # answering plays nothing


@pytest.mark.parametrize("key", [Key.Key_A, Key.Key_2, Key.Key_X])
def test_abx_held_play_key_plays_once(host, hold, make_abx, key):
    abx, handler = make_abx(parent=host)
    hold(key, host)
    assert len(handler.plays) == 1


def test_abx_held_arrow_answers_once(host, hold, make_abx, monkeypatch):
    abx, handler = make_abx(parent=host)
    answers = []
    original = abx._on_answer_clicked
    monkeypatch.setattr(abx, "_on_answer_clicked",
                        lambda label: (answers.append(label), original(label)))
    hold(Key.Key_Left, host)
    assert answers == ["A"]
    assert abx._selected_answer == "A"


def test_abx_enter_submits_only_through_the_gates(host, press, make_abx):
    abx, handler = make_abx(parent=host)

    press(Key.Key_Return, host)  # no answer: nothing happens
    assert abx._rt is None and not hint_is_open(abx)

    press(Key.Key_A, host)
    press(Key.Key_Right, host)
    press(Key.Key_Enter, host)  # B and X not heard: the hint opens
    assert abx._rt is None and hint_is_open(abx)

    press(Key.Key_B, host)
    press(Key.Key_X, host)
    press(Key.Key_Return, host)  # the hint is still open: Enter closes it
    assert abx._rt is None and not hint_is_open(abx)

    stops = handler.stops
    press(Key.Key_Return, host)

    row = abx.get_results().iloc[0]
    assert (row["selected"], row["x"]) == ("B", "proc")
    assert row["correct"] == ("B" if abx._b == "proc" else "A")
    assert bool(row["correct_bool"]) is (row["correct"] == "B")
    assert row["rt"] >= 0
    assert handler.stops == stops + 1
    assert not abx._key_filter_installed


def test_abx_keys_reach_only_the_current_trial_of_a_shared_host(
        host, press, make_abx):
    first, first_handler = make_abx(parent=host)
    for key in (Key.Key_A, Key.Key_B, Key.Key_X, Key.Key_Left,
                Key.Key_Return):
        press(key, host)
    first_results = first.get_results()
    assert first_results["selected"].iloc[0] == "A"

    second, second_handler = make_abx(parent=host)
    for key in (Key.Key_X, Key.Key_Right, Key.Key_Return):
        press(key, host)

    assert first_handler.plays == [first._a, first._b, first._x]
    assert first.get_results().equals(first_results)
    assert second_handler.plays == ["proc"]
    assert second._selected_answer == "B"
    assert second._rt is None  # A and B were not heard


def test_abx_keys_stop_when_the_window_closes(press, make_abx, host):
    abx, handler = make_abx(debug=True)
    press(Key.Key_X, abx)
    assert handler.plays == ["proc"]

    abx.close()
    press(Key.Key_B, host)
    press(Key.Key_Left, host)
    assert handler.plays == ["proc"]
    assert abx._selected_answer is None


# ---------------------------------------------------------------- ScaleTest
@pytest.fixture
def make_scale(pump, configs, stub_handler_cls):
    path = str(configs / "scale_testing.yml")
    ids = list(read_config(path)["SoundDevice"])

    def _make(**kwargs):
        handler = stub_handler_cls(ids)
        scale = ScaleTest(screen={"stimulus": ids[0], **META},
                          stimuli_handler=handler, scale_test_config=path,
                          blocking=False, **kwargs)
        pump()
        return scale, handler

    return _make


def answer_every_scale(scale):
    for spec in scale._questions:
        if spec.interaction == "buttons":
            scale._on_scale_button_clicked(spec, 2)
        else:
            scale._on_slider_changed(spec, 2)


@pytest.mark.parametrize("key", [Key.Key_Space, Key.Key_P])
def test_scale_test_space_and_p_play_like_a_click(host, press, make_scale,
                                                  key):
    scale, handler = make_scale(parent=host)
    clicked, clicked_handler = click_twin(make_scale)
    assert not scale._played

    press(key, host)
    clicked._on_play_clicked()
    assert scale._played and clicked._played
    assert handler.plays == clicked_handler.plays == [scale._stimulus]

    press(key, host)  # a replay
    assert handler.plays == [scale._stimulus] * 2
    assert all(answer is None for answer in scale._answers.values())
    clicked._allow_close = True
    clicked.close()


@pytest.mark.parametrize("key", [Key.Key_Space, Key.Key_P])
def test_scale_test_held_play_key_plays_once(host, hold, press, make_scale,
                                             key):
    scale, handler = make_scale(parent=host)
    hold(key, host)
    assert handler.plays == [scale._stimulus]
    press(key, host)  # a real second press is a replay
    assert handler.plays == [scale._stimulus] * 2


def test_scale_test_leaves_held_arrow_keys_to_qt(make_scale):
    # a focused slider moves on while an arrow key is held
    scale, _ = make_scale()
    for key in (Key.Key_Left, Key.Key_Right, Key.Key_Up, Key.Key_Down):
        event = QKeyEvent(QEvent.Type.KeyPress, key,
                          Qt.KeyboardModifier.NoModifier, "", True)
        assert scale._handle_key_press(event) is False
    scale._allow_close = True
    scale.close()


def test_scale_test_enter_submits_only_through_the_gates(host, press,
                                                         make_scale):
    scale, handler = make_scale(parent=host)

    press(Key.Key_Return, host)  # not heard: the hint opens
    assert scale._rt is None and hint_is_open(scale)

    press(Key.Key_Space, host)
    press(Key.Key_Enter, host)  # closes the hint
    assert scale._rt is None and not hint_is_open(scale)
    press(Key.Key_Enter, host)  # heard, but no scale answered
    assert scale._rt is None and hint_is_open(scale)
    assert scale._key_filter_installed
    press(Key.Key_Enter, host)

    answer_every_scale(scale)
    stops = handler.stops
    press(Key.Key_Return, host)

    results = scale.get_results(None)
    assert len(results) == len(scale._questions)
    assert results["answer"].tolist() == [2] * len(scale._questions)
    assert (results["rt"] >= 0).all()
    assert handler.stops == stops + 1
    assert not scale._key_filter_installed


def test_scale_test_keys_reach_only_the_current_trial_of_a_shared_host(
        host, press, make_scale):
    first, first_handler = make_scale(parent=host)
    press(Key.Key_Space, host)
    answer_every_scale(first)
    press(Key.Key_Return, host)
    first_rt = first._rt
    assert first_rt is not None

    second, second_handler = make_scale(parent=host)
    press(Key.Key_P, host)
    press(Key.Key_Return, host)

    assert first_handler.plays == [first._stimulus]
    assert first._rt == first_rt
    assert second_handler.plays == [second._stimulus]
    assert second._rt is None  # no scale answered


def test_scale_test_keys_stop_when_the_window_closes(press, make_scale, host):
    scale, handler = make_scale(debug=True)
    press(Key.Key_Space, scale)
    assert len(handler.plays) == 1

    scale.close()
    press(Key.Key_Space, host)
    press(Key.Key_P, host)
    assert len(handler.plays) == 1


# ------------------------------------------------------------------- MUSHRA
@pytest.fixture
def make_mushra(pump, configs, stub_handler_cls):
    cfg = read_config(str(configs / "drag_and_drop_mushra.yml"))
    screens = whispy.mushra_screens(cfg)

    def _make(reference=True, **kwargs):
        screen = dict(screens[0])
        if not reference:
            screen["reference"] = None
        handler = stub_handler_cls([1, 2, 3, 4])
        mushra = DragAndDropMUSHRA(screen=screen, stimuli_handler=handler,
                                   drag_and_drop_mushra=cfg, blocking=False,
                                   **kwargs)
        pump()
        return mushra, handler

    return _make


def test_mushra_r_plays_the_reference_like_the_button(host, press,
                                                      make_mushra):
    mushra, handler = make_mushra(parent=host)
    clicked, clicked_handler = click_twin(make_mushra)
    reference = mushra.screen["reference"]
    view, clicked_view = mushra.drag_area.view, clicked.drag_area.view
    assert handler.plays == []

    press(Key.Key_R, host)
    clicked._on_reference_clicked()
    assert handler.plays == clicked_handler.plays == [reference]
    assert view._active_tile_name == view._neutral_tile_name
    assert view._activated_once == clicked_view._activated_once

    press(Key.Key_R, host)  # again: the reference starts from the beginning
    assert handler.plays == [reference, reference]
    assert view._active_tile_name == view._neutral_tile_name
    clicked._allow_close = True
    clicked.close()


def test_mushra_held_r_plays_the_reference_once(host, hold, press,
                                                make_mushra):
    mushra, handler = make_mushra(parent=host)
    reference = mushra.screen["reference"]
    hold(Key.Key_R, host)
    assert handler.plays == [reference]
    press(Key.Key_R, host)  # a real second press restarts it
    assert handler.plays == [reference, reference]


def test_mushra_other_keys_do_nothing(host, press, make_mushra):
    mushra, handler = make_mushra(parent=host)
    for key in (Key.Key_1, Key.Key_Space, Key.Key_Return, Key.Key_A):
        press(key, host)
    assert handler.plays == []
    assert mushra.drag_area.view._active_tile_name is None
    assert mushra._key_filter_installed  # the screen still runs


def test_mushra_without_a_reference_ignores_r(host, press, make_mushra):
    mushra, handler = make_mushra(reference=False, parent=host)
    press(Key.Key_R, host)
    assert handler.plays == []
    assert not mushra._key_filter_installed


def test_mushra_keys_reach_only_the_current_screen_of_a_shared_host(
        host, press, make_mushra):
    first, first_handler = make_mushra(parent=host, debug=True)
    press(Key.Key_R, host)
    first._on_continue_clicked()  # debug=True: no need to hear every tile
    assert not first._key_filter_installed
    first_plays = list(first_handler.plays)

    second, second_handler = make_mushra(parent=host)
    press(Key.Key_R, host)

    assert first_handler.plays == first_plays
    assert second_handler.plays == [second.screen["reference"]]


def test_mushra_keys_stop_when_the_window_closes(press, make_mushra, host):
    mushra, handler = make_mushra(debug=True)
    press(Key.Key_R, mushra)
    assert len(handler.plays) == 1

    mushra.close()
    press(Key.Key_R, host)
    assert len(handler.plays) == 1
