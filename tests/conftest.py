"""Shared fixtures for the whispy test suite.

The Qt tests run headlessly: ``QT_QPA_PLATFORM=offscreen`` is set *before*
anything imports Qt, so no display is needed. Audio is never touched — the
UIs are exercised with :class:`StubHandler`, which only records ``play`` /
``stop`` calls — so no sound device is needed either.
"""
import os
from pathlib import Path

# Must happen before the first Qt import (pytest loads conftest first).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
import sounddevice
from PyQt6.QtWidgets import QApplication

from whispy import abx_screens, staircase_screen
from whispy.interfaces import StimuliHandler

REPO = Path(__file__).resolve().parents[1]
CONFIGS = REPO / "configs"


class StubHandler(StimuliHandler):
    """A stimuli handler that records calls instead of making sound."""

    def __init__(self, ids, fail_stop=False):
        self.stimuli = {i: {} for i in ids}
        self.loop = False
        self.plays = []
        self.stops = 0
        self._fail_stop = fail_stop

    def play(self, stimulus):
        self.plays.append(stimulus)

    def stop(self, stimulus=None):
        self.stops += 1
        if self._fail_stop:
            raise RuntimeError("stop failed (simulated)")


def drag_tile(view, name, x=None):
    """Drag a MUSHRA tile like a participant: press, move, release.

    ``view`` is ``mushra.drag_area.view``. With ``x`` the tile ends at that
    scene x position (the release still clamps it onto the scale); without,
    it is dragged in place. Only a release after a move counts as placing the
    tile for the MUSHRA placement gate; a click alone does not.
    """
    from PyQt6.QtCore import QPointF

    tile = view._tiles[name]
    view._on_tile_pressed(name, QPointF(0, 0))
    if x is not None:
        tile.setX(x)
    tile._moved_since_press = True  # what mouseMoveEvent sets
    view._on_tile_released(name, tile.scenePos())


@pytest.fixture
def stub_handler_cls():
    """The StubHandler class (tests instantiate it with their stimulus ids)."""
    return StubHandler


class FakeOutputDevice:
    """What ``sounddevice`` says about the output device in the tests.

    By default it accepts everything. ``channels`` limits the channels,
    ``refused_rates`` holds sampling rates it does not play, ``missing=True``
    means that the computer has no output device. ``asked`` records every
    ``(channels, samplerate, dtype)`` it was asked about.
    """

    def __init__(self):
        self.channels = 1024
        self.refused_rates = ()
        self.missing = False
        self.asked = []

    def query_devices(self, device=None, kind=None):
        assert kind == "output"
        if self.missing:
            raise sounddevice.PortAudioError("Error querying device -1")
        return {"name": "Fake speakers", "max_output_channels": self.channels}

    def check_output_settings(self, device=None, channels=None, dtype=None,
                              extra_settings=None, samplerate=None):
        self.asked.append((channels, samplerate, dtype))
        if channels > self.channels:
            raise sounddevice.PortAudioError(
                "Invalid number of channels", -9998)
        if samplerate in self.refused_rates:
            raise sounddevice.PortAudioError("Invalid sample rate", -9997)


@pytest.fixture(autouse=True)
def output_device(monkeypatch):
    """Replace the computer's output device, so no test needs a real one."""
    device = FakeOutputDevice()
    monkeypatch.setattr(sounddevice, "query_devices", device.query_devices)
    monkeypatch.setattr(sounddevice, "check_output_settings",
                        device.check_output_settings)
    return device


@pytest.fixture
def configs():
    """Path to the repo's ``configs/`` directory."""
    return CONFIGS


@pytest.fixture
def pump():
    """Process pending Qt events (the offscreen loop never runs by itself)."""

    def _pump():
        QApplication.processEvents()

    return _pump


@pytest.fixture
def abx_screen():
    """The first ABX screen that ``whispy.abx_screens`` builds for one pair."""
    return abx_screens({
        "trial": {"task": "Which matches X?"},
        "pairs": [{"a": "ref", "b": "proc"}],
        "experiment": {"repetitions": 2},
    })[0]


@pytest.fixture
def nafc_screen():
    """The N-AFC screen that ``whispy.staircase_screen`` builds for a level."""
    return staircase_screen({
        "trial": {"standard": "ref", "task": "Pick the odd one out."},
        "test": {"n_choices": 3},
    }, "proc")
