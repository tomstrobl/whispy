"""Offscreen tests for the small window that a screen opens over itself.

A screen has one popup at most, it closes with the trial, and it has one
background color from edge to edge.
"""
import gc
import weakref

import pytest
from conftest import CONFIGS, StubHandler
from PyQt6.QtCore import QEvent, QObject, Qt
from PyQt6.QtGui import QColor, QKeyEvent, QPalette
from PyQt6.QtWidgets import QApplication, QLineEdit, QPlainTextEdit

import whispy
from whispy.ui import (
    ABX, DragAndDropMUSHRA, ExperimentHost, InfoWindow, NAFC, ParticipantID,
    Questionnaire, ScaleTest)
from whispy.utils import load_design, read_config


def _test_ui(cls, config_name, config_key, first_screen):
    config = read_config(str(CONFIGS / config_name))
    return lambda host: cls(
        screen=first_screen(config), blocking=False, parent=host,
        stimuli_handler=StubHandler(list(config["SoundDevice"])),
        **{config_key: config})


# name -> (build the UI in a host, the method behind its Submit or Continue)
UIS = {
    "abx": (
        _test_ui(ABX, "abx.yml", "abx_config",
                 lambda cfg: whispy.abx_screens(cfg)[0]),
        lambda ui: (ui._on_answer_clicked("A"), ui._on_submit_clicked())),
    "nafc": (
        _test_ui(NAFC, "staircase_n_afc.yml", "n_afc_config",
                 lambda cfg: whispy.staircase_screen(
                     cfg, cfg["trial"]["levels"][0])),
        lambda ui: (ui._on_choice_clicked(ui._choices[0], ui._choice_buttons[0]),
                    ui._on_submit_clicked())),
    "scale": (
        _test_ui(ScaleTest, "scale_testing.yml", "scale_test_config",
                 lambda cfg: whispy.scale_test_screens(cfg)[0]),
        lambda ui: ui._on_submit_clicked()),
    "mushra": (
        _test_ui(DragAndDropMUSHRA, "drag_and_drop_mushra.yml",
                 "drag_and_drop_mushra",
                 lambda cfg: whispy.mushra_screens(cfg)[0]),
        lambda ui: ui._on_continue_clicked()),
    "questionnaire": (
        lambda host: Questionnaire(blocking=False, parent=host),
        lambda ui: ui._on_continue_clicked()),
    "participant_id": (
        lambda host: ParticipantID(blocking=False, parent=host),
        lambda ui: ui._on_submit_clicked()),
}


def open_popups():
    return [window for window in QApplication.topLevelWidgets()
            if isinstance(window, InfoWindow) and window.isVisible()]


@pytest.fixture
def host(pump):
    for popup in open_popups():  # left open by another test
        popup.close()
    host = ExperimentHost()
    pump()
    yield host
    host.close()
    pump()


@pytest.fixture(params=UIS)
def refused(request, host, pump):
    """A screen whose Submit was refused, and a function to press it again."""
    build, submit = UIS[request.param]
    ui = build(host)
    pump()

    def press():
        submit(ui)
        pump()

    press()
    assert not ui.released
    return ui, press


def test_a_repeated_submit_keeps_one_popup(refused):
    ui, press = refused
    first = ui._popup
    for _ in range(4):
        press()
    assert open_popups() == [first]


def test_a_popup_that_was_closed_opens_again(refused, pump):
    ui, press = refused
    ui._popup.continue_button.click()
    pump()
    assert open_popups() == []
    press()
    assert open_popups() == [ui._popup]


def test_the_end_of_the_trial_closes_its_popup(refused, pump):
    ui, _ = refused
    ui.unblock()
    pump()
    assert open_popups() == []


def test_closing_the_window_closes_its_popup(refused, host, pump):
    host.close()
    pump()
    assert open_popups() == []


def test_another_text_replaces_the_popup(host, pump):
    """MUSHRA: the description of the scale, then the hint of Continue."""
    ui = UIS["mushra"][0](host)
    ui.drag_area._on_info_button_clicked()
    pump()
    description = open_popups()
    assert len(description) == 1
    ui._on_continue_clicked()
    pump()
    assert open_popups() == [ui._popup]
    assert ui._popup is not description[0]
    assert "listen to each sound" in ui._popup._info_text


def test_a_closed_popup_outlives_the_change_of_focus(refused, pump):
    """Freed too early, it crashed Python when the next trial got the focus."""
    ui, _ = refused
    popup = weakref.ref(ui._popup)
    ui.unblock()
    ui._popup = None
    gc.collect()
    assert popup() is not None and not popup().isVisible()


def test_a_popup_has_one_background_color_up_to_its_edges(pump):
    """Its window is higher than its content; that part was black on a Mac in
    dark mode."""
    app = QApplication.instance()
    before = app.palette()
    dark = QPalette(before)
    dark.setColor(QPalette.ColorRole.Window, QColor("#202020"))
    app.setPalette(dark)
    try:
        popup = InfoWindow("A short hint.", blocking=False)
        popup.resize(popup.width() + 20, popup.height() + 20)
        pump()
        image = popup.grab().toImage()
        popup.close()
    finally:
        app.setPalette(before)
    right, bottom = image.width() - 1, image.height() - 1
    edges = {image.pixelColor(x, y).name()
             for x in (0, right // 2, right) for y in (0, 1, bottom - 1, bottom)}
    assert edges == {
        QColor(load_design()["window_background_color"]).name()}


# --- Enter ------------------------------------------------------------------
ENTER_IS_SUBMIT = ("abx", "nafc", "scale")  # they have a key filter for it


@pytest.fixture
def key(pump):
    """Send one real key press through the application."""
    def _key(key, target, auto_repeat=False, text=""):
        QApplication.sendEvent(target, QKeyEvent(
            QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier, text,
            auto_repeat))
        pump()

    return _key


def receivers(ui):
    """Everything that Qt can send a key to while the popup is open."""
    popup, window = ui._popup, ui._host
    return {
        "popup": popup, "popup button": popup.continue_button,
        "popup native window": popup.windowHandle(),
        "test window": window, "test native window": window.windowHandle()}


@pytest.mark.parametrize("enter", [Qt.Key.Key_Return, Qt.Key.Key_Enter])
@pytest.mark.parametrize("receiver", [
    "popup", "popup button", "popup native window"])
def test_enter_in_the_popup_closes_it(refused, key, receiver, enter):
    ui, press = refused
    key(enter, receivers(ui)[receiver])
    assert open_popups() == []
    assert QApplication.activeWindow() is ui._host  # it gets the next key
    assert not ui.released
    press()  # and it opens again
    assert open_popups() == [ui._popup]


@pytest.mark.parametrize("name", ENTER_IS_SUBMIT)
@pytest.mark.parametrize("receiver", [
    "popup", "popup native window", "test window", "test native window"])
def test_enter_closes_the_popup_and_the_next_enter_submits(
        host, key, name, receiver):
    ui = UIS[name][0](host)
    UIS[name][1](ui)
    submits = []
    original = ui._on_submit_clicked
    ui._on_submit_clicked = lambda: (submits.append(True), original())

    for _ in range(3):
        key(Qt.Key.Key_Return, receivers(ui)[receiver])
        assert open_popups() == [] and submits == []
        key(Qt.Key.Key_Return, host)
        assert open_popups() == [ui._popup] and submits == [True]
        submits.clear()

    key(Qt.Key.Key_Return, receivers(ui)[receiver])
    ui._debug = True  # the gate is open now
    key(Qt.Key.Key_Return, host)
    assert ui.released and open_popups() == []


@pytest.mark.parametrize("name", ENTER_IS_SUBMIT)
def test_a_held_enter_is_one_press(host, key, name):
    ui = UIS[name][0](host)
    UIS[name][1](ui)
    ui._close_popup()

    def hold():
        key(Qt.Key.Key_Return, QApplication.activeWindow() or host)
        after_press = open_popups()
        for target in (host, host.windowHandle(), ui._popup,
                       ui._popup.continue_button) * 3:
            key(Qt.Key.Key_Return, target, auto_repeat=True)
            assert open_popups() == after_press
        assert not ui.released

    hold()  # opens the hint and does not close it
    assert open_popups() == [ui._popup]
    ui._debug = True  # from here a submit would end the trial
    hold()  # closes the hint and does not submit
    assert open_popups() == []
    key(Qt.Key.Key_Return, host)
    assert ui.released


def test_the_other_keys_of_a_trial_work_while_the_popup_is_open(host, key):
    keys = {"abx": [Qt.Key.Key_A, Qt.Key.Key_2, Qt.Key.Key_X],
            "nafc": [Qt.Key.Key_1, Qt.Key.Key_2, Qt.Key.Key_3],
            "scale": [Qt.Key.Key_Space, Qt.Key.Key_P],
            "mushra": [Qt.Key.Key_R]}
    for name, trial_keys in keys.items():
        ui = UIS[name][0](host)
        UIS[name][1](ui)
        popup = ui._popup
        plays = ui.stimuli_handler.plays
        for target in (popup, popup.windowHandle(), host):
            for trial_key in trial_keys:
                before = len(plays)
                key(trial_key, target)
                assert len(plays) == before + 1
        assert open_popups() == [popup]
        ui.unblock()

    abx = UIS["abx"][0](host)
    UIS["abx"][1](abx)
    key(Qt.Key.Key_Right, abx._popup)
    assert abx._selected_answer == "B" and open_popups() == [abx._popup]


def test_enter_in_a_text_field_stays_with_the_field(host, key):
    """The popup is open, but the participant types in the window below it."""
    ui = UIS["questionnaire"][0](host)
    UIS["questionnaire"][1](ui)
    popup = ui._popup
    field = QPlainTextEdit(host.centralWidget())
    key(Qt.Key.Key_A, field, text="a")
    key(Qt.Key.Key_Return, field, text="\r")
    assert field.toPlainText() == "a\n" and open_popups() == [popup]

    # an Enter that closes the popup and is held types nothing in the field
    key(Qt.Key.Key_Return, popup, text="\r")
    for _ in range(3):
        key(Qt.Key.Key_Return, field, auto_repeat=True, text="\r")
    assert field.toPlainText() == "a\n" and open_popups() == []
    key(Qt.Key.Key_Return, field, text="\r")
    key(Qt.Key.Key_Return, field, auto_repeat=True, text="\r")
    assert field.toPlainText() == "a\n\n\n"


def test_a_held_enter_does_not_open_the_id_hint_again(host, key):
    ui = UIS["participant_id"][0](host)
    last = host.findChildren(QLineEdit)[-1]
    key(Qt.Key.Key_Return, last)
    popup = ui._popup
    assert open_popups() == [popup]
    key(Qt.Key.Key_Return, popup, auto_repeat=True)
    assert open_popups() == [popup]
    key(Qt.Key.Key_Return, popup)
    key(Qt.Key.Key_Return, last, auto_repeat=True)
    assert open_popups() == []
    key(Qt.Key.Key_Return, last)
    assert open_popups() == [ui._popup]


def test_a_closed_popup_no_longer_gets_the_keys(refused, key, monkeypatch):
    seen = []
    original = InfoWindow.eventFilter

    def spy(popup, obj, event):
        if event.type() == QEvent.Type.KeyPress:
            seen.append(popup)
        return original(popup, obj, event)

    monkeypatch.setattr(InfoWindow, "eventFilter", spy)
    ui, press = refused
    ui._popup.continue_button.click()
    key(Qt.Key.Key_F5, ui._host)
    assert seen == []
    press()
    key(Qt.Key.Key_Return, ui._popup)
    key(Qt.Key.Key_F5, ui._host)  # ends the wait for auto-repeats
    assert seen  # the spy works
    seen.clear()
    key(Qt.Key.Key_F5, ui._host)
    assert seen == []


def test_enter_survives_a_garbage_collection_at_a_focus_change(refused, key):
    """The popup can be the receiver of the key event that closes it."""
    focus_events = (
        QEvent.Type.FocusIn, QEvent.Type.FocusOut,
        QEvent.Type.FocusAboutToChange, QEvent.Type.WindowActivate,
        QEvent.Type.WindowDeactivate, QEvent.Type.KeyPress)

    class Collect(QObject):
        def eventFilter(self, obj, event):
            if event.type() in focus_events:
                gc.collect()
            return False

    ui, press = refused
    app = QApplication.instance()
    collect = Collect()
    app.installEventFilter(collect)
    gc.freeze()  # look only at the objects made from here on: much faster
    try:
        for _ in range(12):  # more than are kept in _recently_closed
            key(Qt.Key.Key_Return, ui._popup.continue_button)
            assert open_popups() == []
            press()
            assert len(open_popups()) == 1
    finally:
        gc.unfreeze()
        app.removeEventFilter(collect)
