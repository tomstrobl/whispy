"""Offscreen tests for the small window that a screen opens over itself.

A screen has one popup at most, it closes with the trial, and it has one
background color from edge to edge.
"""
import gc
import weakref

import pytest
from conftest import CONFIGS, StubHandler
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QApplication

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
