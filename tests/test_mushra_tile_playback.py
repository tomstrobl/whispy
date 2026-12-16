"""A MUSHRA tile's play and stop calls never raise inside a Qt slot.

Activating or deactivating a tile runs the handler's ``play`` / ``stop`` in a
Qt slot. An exception there goes to ``sys.excepthook``; in plain Python PyQt6
then aborts the whole process with a participant seated. The tests install a
recording ``sys.excepthook`` so such an exception is counted, not fatal.
"""
import sys

import pytest

import whispy
from whispy.interfaces import SoundDevice, StimuliHandler
from whispy.ui import DragAndDropMUSHRA
from whispy.utils import read_config

from conftest import drag_tile


class _RecordingHandler(StimuliHandler):
    """Records every play and stop with its stimulus id; may raise on both."""

    def __init__(self, ids, fail=False):
        self.stimuli = {i: {} for i in ids}
        self.loop = True
        self.plays = []
        self.stops = []
        self._fail = fail

    def play(self, stimulus):
        self.plays.append(stimulus)
        if self._fail:
            raise RuntimeError("play failed (simulated)")

    def stop(self, stimulus=None):
        self.stops.append(stimulus)
        if self._fail:
            raise RuntimeError("stop failed (simulated)")


class _StringKeySoundDevice(SoundDevice):
    """A ``SoundDevice`` whose stimuli have string keys, with no audio."""

    def __init__(self, ids):
        self.stimuli = {str(i): {} for i in ids}
        self.loop = True
        self.plays = []

    def play(self, stimulus):
        if stimulus not in self.stimuli:
            raise KeyError(stimulus)
        self.plays.append(stimulus)

    def stop(self, stimulus=None):
        pass


@pytest.fixture
def hook_calls(monkeypatch):
    """Exceptions that reach ``sys.excepthook`` (a raising Qt slot)."""
    calls = []
    monkeypatch.setattr(sys, "excepthook", lambda *args: calls.append(args[1]))
    return calls


@pytest.fixture
def mushra_screen(configs):
    cfg = read_config(str(configs / "drag_and_drop_mushra.yml"))
    return cfg, whispy.mushra_screens(cfg)[0]


def _build(cfg, screen, handler, pump):
    mushra = DragAndDropMUSHRA(screen=screen, stimuli_handler=handler,
                               drag_and_drop_mushra=cfg, blocking=False)
    pump()
    return mushra


def _activate_every_tile(mushra, pump):
    view = mushra.drag_area.view
    for name in list(view._tiles):
        view._set_active_tile(name, allow_reference_fallback=False)
        pump()
        if name != view._neutral_tile_name:
            drag_tile(view, name)  # the placement gate, no debug
            pump()
    return view


def test_failing_play_and_stop_never_reach_excepthook(mushra_screen, pump,
                                                       hook_calls):
    cfg, screen = mushra_screen
    ids = [screen["reference"]] + list(screen["test"])
    handler = _RecordingHandler(ids, fail=True)
    mushra = _build(cfg, screen, handler, pump)
    try:
        view = _activate_every_tile(mushra, pump)
        mushra._on_continue_clicked()
        pump()

        assert hook_calls == []
        assert len(handler.plays) >= len(view._tiles)
        assert view.all_tiles_activated_once()
        assert mushra._rt is not None
    finally:
        mushra.close()


def test_working_handler_gets_the_stimulus_id(mushra_screen, pump, hook_calls):
    cfg, screen = mushra_screen
    handler = _RecordingHandler([screen["reference"]] + list(screen["test"]))
    mushra = _build(cfg, screen, handler, pump)
    try:
        view = mushra.drag_area.view
        handler.plays.clear()
        handler.stops.clear()
        view._set_active_tile(None, allow_reference_fallback=False)
        view._set_active_tile("1", allow_reference_fallback=False)
        view._set_active_tile("2", allow_reference_fallback=False)
        pump()

        assert handler.plays == [screen["test"][0], screen["test"][1]]
        assert handler.stops == [screen["test"][0]]
        assert hook_calls == []
    finally:
        mushra.close()


def test_sound_device_play_retries_with_a_string_key(mushra_screen, pump,
                                                      hook_calls):
    cfg, screen = mushra_screen
    assert not isinstance(screen["test"][0], str)  # demo ids are numbers
    handler = _StringKeySoundDevice([screen["reference"]] + list(screen["test"]))
    mushra = _build(cfg, screen, handler, pump)
    try:
        view = mushra.drag_area.view
        handler.plays.clear()
        view._set_active_tile("1", allow_reference_fallback=False)
        pump()

        assert handler.plays == [str(screen["test"][0])]
        assert hook_calls == []
    finally:
        mushra.close()
