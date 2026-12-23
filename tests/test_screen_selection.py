"""Monitor selection with two simulated screens.

The ``screen:`` key in ``configs/design.yml`` picks the monitor the experiment
opens on, so a participant sees it and the researcher's monitor does not. The
suite's own process has one offscreen screen, on which every setting resolves
to the primary screen, so these tests run a short script in a subprocess with
two simulated monitors (``QT_QPA_PLATFORM=offscreen:configfile=<json>``):

- primary: "Built-in Display", 1920 x 1080 at x = 0,
- second:  "Display",          1280 x 720 at x = 1920.

The name of the second screen is also a substring of the primary's name, so
``screen: Display`` must take the exact match, not the first substring match.
(The offscreen platform lists its screens sorted by name; these names keep the
primary first in either order.)
The script prints one JSON line; the tests assert on it.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

SCREENS = {"screens": [
    {"name": "Built-in Display", "x": 0, "y": 0, "width": 1920, "height": 1080,
     "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1},
    {"name": "Display", "x": 1920, "y": 0, "width": 1280, "height": 720,
     "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1},
]}

SCRIPT = r'''
import json
import os

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QWidget

import whispy
from whispy.interfaces import StimuliHandler
from whispy.ui import NAFC, ExperimentHost
from whispy.ui.base import ensure_qapplication, resolve_screen
from whispy.utils import read_config

ensure_qapplication()
QTimer.singleShot(120000, lambda: os._exit(3))  # never hang the suite


class Handler(StimuliHandler):
    def __init__(self, ids):
        self.stimuli = {i: {} for i in ids}

    def play(self, stimulus):
        pass

    def stop(self, stimulus=None):
        pass


def pump():
    for _ in range(5):
        QApplication.processEvents()


def rect(r):
    return [r.x(), r.y(), r.width(), r.height()]


def host_state(host):
    return {"screen": QWidget.screen(host).name(),
            "geometry": rect(host.geometry()),
            "frame": rect(host.frameGeometry())}


out = {"screens": [{"name": s.name(), "geometry": rect(s.geometry())}
                   for s in QApplication.screens()]}
if len(out["screens"]) >= 2:
    out["resolve"] = {
        repr(setting): resolve_screen(setting).name()
        for setting in (None, "primary", 0, 1, "Display",
                        "display", "Built-in Display", 2, "no such monitor")}

    # A fullscreen host and a windowed host, both asked for screen 1.
    for name, window_size in (("fullscreen", "fullscreen"),
                              ("windowed", [800, 600])):
        host = ExperimentHost(design={"screen": 1, "window_size": window_size})
        pump()
        out["host_" + name] = host_state(host)
        host.close()
        pump()

    # A host on screen 1; the next UI's own config asks for screen 0.
    cfg = read_config("configs/staircase_n_afc.yml")
    host = ExperimentHost(design=dict(cfg["ui"], screen=1))
    pump()
    before = host_state(host)
    cfg["ui"] = dict(cfg["ui"], screen=0, window_size="fullscreen")
    nafc = NAFC(screen=whispy.Staircase.from_config(cfg).next_screen(),
                stimuli_handler=Handler(list(cfg["SoundDevice"])),
                n_afc_config=cfg, blocking=False, parent=host)
    pump()
    out["shared_host"] = {
        "before": before,
        "after": host_state(host),
        "nafc_layout_size": [nafc._window_width, nafc._window_height],
    }
    nafc.unblock()
    host.close()
    pump()

print("RESULT " + json.dumps(out))
'''


@pytest.fixture(scope="module")
def two_screens(tmp_path_factory):
    """Run the script with two simulated screens and return its JSON."""
    config_file = tmp_path_factory.mktemp("screens") / "screens.json"
    config_file.write_text(json.dumps(SCREENS))
    env = dict(os.environ,
               QT_QPA_PLATFORM=f"offscreen:configfile={config_file}",
               PYTHONPATH=os.pathsep.join(
                   filter(None, [str(REPO), os.environ.get("PYTHONPATH")])))
    run = subprocess.run([sys.executable, "-c", SCRIPT], cwd=REPO, env=env,
                         capture_output=True, text=True, timeout=150)
    lines = [line for line in run.stdout.splitlines()
             if line.startswith("RESULT ")]
    assert run.returncode == 0 and lines, (
        f"screen script failed ({run.returncode}):\n{run.stdout}\n{run.stderr}")
    result = json.loads(lines[-1][len("RESULT "):])
    if len(result["screens"]) < 2:
        pytest.skip("this Qt offscreen platform cannot simulate two screens "
                    f"(it gave {len(result['screens'])})")
    return result


def _inside(rect, screen_rect):
    """Whether the centre of ``rect`` lies on ``screen_rect`` ([x, y, w, h])."""
    cx = rect[0] + rect[2] / 2
    cy = rect[1] + rect[3] / 2
    x, y, w, h = screen_rect
    return x <= cx < x + w and y <= cy < y + h


def test_the_simulated_screens_are_there(two_screens):
    names = [s["name"] for s in two_screens["screens"]]
    assert names == ["Built-in Display", "Display"]


@pytest.mark.parametrize("setting, expected", [
    (1, "Display"),                   # an index
    ("Display", "Display"),           # the exact name, also in screen 0's name
    ("display", "Display"),           # the name, case ignored
    (0, "Built-in Display"),
    ("Built-in Display", "Built-in Display"),
    (None, "Built-in Display"),       # the default is the primary screen
    ("primary", "Built-in Display"),
    (2, "Built-in Display"),          # out of range falls back to primary
    ("no such monitor", "Built-in Display"),
])
def test_resolve_screen_picks_the_configured_screen(two_screens, setting,
                                                    expected):
    assert two_screens["resolve"][repr(setting)] == expected


@pytest.mark.parametrize("mode", ["fullscreen", "windowed"])
def test_host_opens_on_the_configured_screen(two_screens, mode):
    second = two_screens["screens"][1]["geometry"]
    host = two_screens["host_" + mode]
    assert host["screen"] == "Display"
    assert _inside(host["frame"], second), (host, second)
    if mode == "fullscreen":
        # It covers the second monitor, not a primary-sized area beside it.
        assert host["geometry"][2:] == second[2:]


def test_visible_host_stays_on_its_screen(two_screens):
    """A UI shown in a running host keeps the host's monitor and its size."""
    shared = two_screens["shared_host"]
    second = two_screens["screens"][1]["geometry"]
    assert shared["before"]["screen"] == "Display"
    assert shared["after"] == shared["before"]
    # The N-AFC lays out for the monitor it is shown on, not for the
    # primary screen its own `screen: 0` names.
    assert shared["nafc_layout_size"] == second[2:]
