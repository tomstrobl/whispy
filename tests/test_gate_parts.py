"""Offscreen tests: each gate before submit holds when only one part is missing.

A gate that checks several things (ABX: A, B and X played; ScaleTest: the
stimulus played and every scale touched; MUSHRA: every tile activated and
every test tile dragged onto the scale) must
hold when all parts but one are done. Each test does everything except one
part, submits, and checks that the trial is still running and that a hint
opened. A last test per UI does the missing part too and checks that the
trial then ends, so the gate, and not something else, held it.
"""
from pathlib import Path

import pytest
from PyQt6.QtCore import QPointF
from PyQt6.QtWidgets import QApplication

import whispy
from whispy.ui import ABX, DragAndDropMUSHRA, ExperimentHost, ScaleTest
from whispy.utils import read_config

from conftest import drag_tile

META = {"task": "t", "block": 0, "section": 0, "trial_id": 1,
        "block_name": "b", "section_name": "s"}


@pytest.fixture
def host(pump):
    h = ExperimentHost()
    pump()
    yield h
    # close the host and every hint window a test opened, so no window and
    # no key filter lives on into the next test
    for widget in QApplication.topLevelWidgets():
        if widget.isVisible():
            widget._allow_close = True
            widget.close()
    pump()


def is_open(window):
    return window is not None and window.isVisible()


# ---------------------------------------------------------------------- ABX
@pytest.fixture
def make_abx(host, pump, configs, stub_handler_cls):
    def _make():
        handler = stub_handler_cls(["ref", "proc"])
        abx = ABX(screen={"a": "ref", "b": "proc", "x": "proc", **META},
                  stimuli_handler=handler,
                  abx_config=str(configs / "abx.yml"), blocking=False,
                  parent=host)
        pump()
        return abx, handler

    return _make


@pytest.mark.parametrize("missing", ["A", "B", "X"])
def test_abx_does_not_submit_with_one_interval_unheard(make_abx, pump,
                                                       missing):
    abx, handler = make_abx()
    for label in "ABX":
        if label != missing:
            abx._on_play_clicked(label)
    abx._on_answer_clicked("A")
    stops = handler.stops

    abx._on_submit_clicked()
    pump()

    assert abx._rt is None
    assert abx._key_filter_installed  # unblock() was not called
    assert handler.stops == stops
    assert is_open(abx._listen_info_window)


def test_abx_submits_once_every_interval_is_heard(make_abx, pump):
    abx, _ = make_abx()
    for label in "ABX":
        abx._on_play_clicked(label)
    abx._on_answer_clicked("A")

    abx._on_submit_clicked()
    pump()

    assert abx._rt is not None
    assert not abx._key_filter_installed
    assert abx._listen_info_window is None


# ---------------------------------------------------------------- ScaleTest
@pytest.fixture
def make_scale(host, pump, configs, stub_handler_cls):
    path = str(configs / "scale_testing.yml")
    ids = list(read_config(path)["SoundDevice"])

    def _make():
        handler = stub_handler_cls(ids)
        scale = ScaleTest(screen={"stimulus": ids[0], **META},
                          stimuli_handler=handler, scale_test_config=path,
                          blocking=False, parent=host)
        pump()
        return scale, handler

    return _make


def answer_scales(scale, skip=None):
    for spec in scale._questions:
        if spec.qid == skip:
            continue
        if spec.interaction == "buttons":
            scale._on_scale_button_clicked(spec, 2)
        else:
            scale._on_slider_changed(spec, 2)


def assert_scale_still_open(scale, handler, stops):
    assert scale._rt is None
    assert scale._key_filter_installed  # unblock() was not called
    assert handler.stops == stops
    assert not scale._submit_button.isEnabled()
    assert is_open(scale._hint_info_window)


def test_scale_test_does_not_submit_without_the_stimulus_played(make_scale,
                                                                pump):
    scale, handler = make_scale()
    answer_scales(scale)
    stops = handler.stops

    scale._on_submit_clicked()
    pump()

    assert handler.plays == []
    assert_scale_still_open(scale, handler, stops)


def test_scale_test_does_not_submit_with_one_scale_untouched(make_scale,
                                                             pump):
    scale, handler = make_scale()
    assert len(scale._questions) > 1  # else "one of several" says nothing
    scale._on_play_clicked()
    answer_scales(scale, skip=scale._questions[-1].qid)
    stops = handler.stops

    scale._on_submit_clicked()
    pump()

    assert_scale_still_open(scale, handler, stops)


def test_scale_test_submits_once_heard_and_answered(make_scale, pump):
    scale, _ = make_scale()
    scale._on_play_clicked()
    answer_scales(scale)
    assert scale._submit_button.isEnabled()

    scale._on_submit_clicked()
    pump()

    assert scale._rt is not None
    assert not scale._key_filter_installed
    assert scale._hint_info_window is None


# ------------------------------------------------------------------- MUSHRA
MUSHRA_CONFIG = Path(__file__).resolve().parents[1] / "configs" / "drag_and_drop_mushra.yml"


def _mushra_tiles():
    """The tile names of the demo's first screen: "R" and one per test id."""
    screen = whispy.mushra_screens(read_config(str(MUSHRA_CONFIG)))[0]
    reference = ["R"] if screen["reference"] is not None else []
    return reference + [str(i + 1) for i in range(len(screen["test"]))]


MUSHRA_TILES = _mushra_tiles()


@pytest.fixture
def make_mushra(host, pump, stub_handler_cls):
    cfg = read_config(str(MUSHRA_CONFIG))
    screen = dict(whispy.mushra_screens(cfg)[0])

    def _make(debug=False):
        handler = stub_handler_cls([1, 2, 3, 4])
        mushra = DragAndDropMUSHRA(screen=dict(screen),
                                   stimuli_handler=handler,
                                   drag_and_drop_mushra=cfg, blocking=False,
                                   parent=host, debug=debug)
        pump()
        return mushra, handler

    return _make


def activate(mushra, names):
    """Press each tile like a participant: it becomes active and plays."""
    view = mushra.drag_area.view
    for name in names:
        view._on_tile_pressed(name, QPointF(0, 0))
        view._on_tile_released(name, QPointF(0, 0))


@pytest.mark.parametrize("missing", MUSHRA_TILES)
def test_mushra_does_not_continue_with_one_tile_unheard(make_mushra, pump,
                                                        missing):
    mushra, handler = make_mushra()
    assert sorted(mushra.drag_area.view._tiles) == sorted(MUSHRA_TILES)
    activate(mushra, [name for name in MUSHRA_TILES if name != missing])
    stops = handler.stops

    mushra._on_continue_clicked()
    pump()

    assert getattr(mushra, "_rt", None) is None
    assert mushra._key_filter_installed  # unblock() was not called
    assert handler.stops == stops
    assert is_open(mushra._continue_info_window)


MUSHRA_TEST_TILES = [name for name in MUSHRA_TILES if name != "R"]


def assert_mushra_still_open(mushra, handler, stops, hint):
    assert getattr(mushra, "_rt", None) is None
    assert mushra._key_filter_installed  # unblock() was not called
    assert handler.stops == stops
    assert is_open(mushra._continue_info_window)
    assert hint in mushra._continue_info_window._formatted_text


def test_mushra_click_moves_tile_onto_the_scale_minimum(make_mushra):
    """Why the gate counts drags and not positions: a click alone moves a
    staged tile onto the scale, where it reads as the minimum rating."""
    mushra, _ = make_mushra()
    view = mushra.drag_area.view
    activate(mushra, ["1"])
    assert view.get_values()["1"] == view._values[0]
    assert "1" not in view._placed_once


@pytest.mark.parametrize("unplaced", MUSHRA_TEST_TILES)
def test_mushra_does_not_continue_with_one_tile_only_clicked(make_mushra, pump,
                                                             unplaced):
    mushra, handler = make_mushra()
    view = mushra.drag_area.view
    activate(mushra, MUSHRA_TILES)
    for name in MUSHRA_TEST_TILES:
        if name != unplaced:
            drag_tile(view, name)
    assert view.all_tiles_activated_once()
    assert not view.all_tiles_placed_once()
    stops = handler.stops

    mushra._on_continue_clicked()
    pump()

    assert_mushra_still_open(mushra, handler, stops, "drag each sound")


def test_mushra_unheard_hint_comes_before_the_placement_hint(make_mushra, pump):
    mushra, handler = make_mushra()
    activate(mushra, MUSHRA_TILES[:-1])
    stops = handler.stops

    mushra._on_continue_clicked()
    pump()

    assert_mushra_still_open(mushra, handler, stops, "listen to each sound")


def test_mushra_double_click_places_a_tile(make_mushra):
    mushra, _ = make_mushra()
    view = mushra.drag_area.view
    for name in MUSHRA_TEST_TILES:
        view._on_tile_double_clicked(name, QPointF(0, 0))
    assert view.all_tiles_placed_once()


def test_mushra_debug_continues_without_placing(make_mushra, pump):
    mushra, _ = make_mushra(debug=True)
    activate(mushra, MUSHRA_TILES)

    mushra._on_continue_clicked()
    pump()

    assert mushra._rt is not None


def test_mushra_continues_once_every_tile_is_heard_and_placed(make_mushra,
                                                              pump):
    mushra, _ = make_mushra()
    view = mushra.drag_area.view
    activate(mushra, MUSHRA_TILES)
    for name in MUSHRA_TEST_TILES:  # the reference is never placed
        drag_tile(view, name)
    assert view.all_tiles_activated_once()
    assert view.all_tiles_placed_once()

    mushra._on_continue_clicked()
    pump()

    assert mushra._rt is not None
    assert not mushra._key_filter_installed
    assert mushra._continue_info_window is None
