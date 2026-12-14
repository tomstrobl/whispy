"""The submit-gate popups open on the monitor of the test window.

The suite's own process has a single offscreen screen, so these tests run a
short script in a subprocess whose offscreen platform simulates two monitors:
"left" (primary, 1920 x 1080 at x=0) and "right" (1280 x 720 at x=1920).
The experiment runs on "right" (``ui: screen: right``) while ``design.yml``
says ``screen: primary``; every popup a test window opens must appear on
"right", inside and centered on the test window.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

_SCREENS = {"screens": [
    {"name": "left", "x": 0, "y": 0, "width": 1920, "height": 1080,
     "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1},
    {"name": "right", "x": 1920, "y": 0, "width": 1280, "height": 720,
     "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1}]}

_SCRIPT = textwrap.dedent("""
    import json, os, sys
    sys.path.insert(0, os.getcwd())
    sys.path.insert(0, os.path.join(os.getcwd(), "tests"))
    from PyQt6.QtCore import QTimer
    from PyQt6.QtGui import QGuiApplication
    from PyQt6.QtWidgets import QApplication, QWidget

    import whispy
    from conftest import StubHandler
    from whispy.ui import (ABX, NAFC, DragAndDropMUSHRA, ExperimentHost,
                           InfoWindow, Questionnaire, ScaleTest)
    from whispy.ui.base import ensure_qapplication
    from whispy.utils import read_config

    ensure_qapplication()
    QTimer.singleShot(30000, lambda: os._exit(3))  # never hang
    out = {"screens": len(QGuiApplication.screens())}

    def pump():
        for _ in range(5):
            QApplication.processEvents()

    def where(popup, host):
        pump()
        geometry, center = popup.geometry(), popup.geometry().center()
        host_center = host.geometry().center()
        info = {
            "screen": QWidget.screen(popup).name(),
            "inside": host.geometry().contains(geometry),
            "offset": [abs(center.x() - host_center.x()),
                       abs(center.y() - host_center.y())],
        }
        popup._on_continue_clicked()
        pump()
        return info

    def host_on_right(cfg):
        cfg["ui"] = dict(cfg["ui"], screen="right")
        host = ExperimentHost(design=cfg["ui"])
        pump()
        out.setdefault("hosts", []).append(QWidget.screen(host).name())
        return host

    cfg = read_config("configs/staircase_n_afc.yml")
    host = host_on_right(cfg)
    nafc = NAFC(screen=whispy.Staircase.from_config(cfg).next_screen(),
                stimuli_handler=StubHandler(list(cfg["SoundDevice"])),
                n_afc_config=cfg, blocking=False, parent=host)
    pump()
    nafc._selected = 0
    nafc._on_submit_clicked()
    out["nafc"] = where(nafc._listen_info_window, host)
    nafc.unblock()
    host.close()

    cfg = read_config("configs/abx.yml")
    host = host_on_right(cfg)
    abx = ABX(screen=whispy.abx_screens(cfg)[0],
              stimuli_handler=StubHandler(list(cfg["SoundDevice"])),
              abx_config=cfg, blocking=False, parent=host)
    pump()
    abx._on_answer_clicked("A")
    abx._on_submit_clicked()
    out["abx"] = where(abx._listen_info_window, host)
    abx.unblock()
    host.close()

    cfg = read_config("configs/scale_testing.yml")
    host = host_on_right(cfg)
    scale = ScaleTest(screen=whispy.scale_test_screens(cfg)[0],
                      stimuli_handler=StubHandler(list(cfg["SoundDevice"])),
                      scale_test_config=cfg, blocking=False, parent=host)
    pump()
    scale._on_submit_clicked()
    out["scale"] = where(scale._hint_info_window, host)
    scale.unblock()
    host.close()

    cfg = read_config("configs/drag_and_drop_mushra.yml")
    host = host_on_right(cfg)
    screen = whispy.mushra_screens(cfg)[0]
    ids = [screen["reference"]] + list(screen["test"])
    mushra = DragAndDropMUSHRA(screen=screen, stimuli_handler=StubHandler(ids),
                               drag_and_drop_mushra=cfg, blocking=False,
                               parent=host)
    pump()
    mushra._on_continue_clicked()
    out["mushra_gate"] = where(mushra._continue_info_window, host)
    mushra.drag_area._on_info_button_clicked()
    out["mushra_info"] = where(mushra.drag_area._info_window, host)
    mushra.unblock()
    host.close()

    host = host_on_right({"ui": {}})
    questionnaire = Questionnaire(
        questionnaire="configs/questionnaires/questionnaire_consent.yml",
        blocking=False, parent=host)
    pump()
    questionnaire._on_continue_clicked()
    out["questionnaire"] = where(questionnaire._continue_info_window, host)
    questionnaire.unblock()
    host.close()
    pump()

    # No test window open: a popup still follows design.yml (primary).
    popup = InfoWindow("Hello", blocking=False)
    pump()
    out["no_opener"] = QWidget.screen(popup).name()
    popup._on_continue_clicked()
    # A closed test window cannot place a popup either.
    try:
        popup = InfoWindow("Hello", blocking=False, screen_of=host)
    except TypeError:  # an InfoWindow without screen_of
        out["closed_opener"] = None
    else:
        pump()
        out["closed_opener"] = QWidget.screen(popup).name()
        popup._on_continue_clicked()
    pump()
    print("RESULT " + json.dumps(out))
""")

_POPUPS = ["nafc", "abx", "scale", "mushra_gate", "mushra_info", "questionnaire"]


@pytest.fixture(scope="module")
def two_screen_run(tmp_path_factory):
    folder = tmp_path_factory.mktemp("two_screens")
    config_file = folder / "screens.json"
    config_file.write_text(json.dumps(_SCREENS))
    env = dict(os.environ,
               QT_QPA_PLATFORM=f"offscreen:configfile={config_file}")
    done = subprocess.run(
        [sys.executable, "-c", _SCRIPT], cwd=REPO, env=env,
        capture_output=True, text=True, timeout=60)
    lines = [line for line in done.stdout.splitlines()
             if line.startswith("RESULT ")]
    assert done.returncode == 0 and lines, done.stdout + done.stderr
    out = json.loads(lines[-1][len("RESULT "):])
    if out["screens"] < 2:
        pytest.skip("the offscreen platform did not simulate two screens")
    assert set(out["hosts"]) == {"right"}
    return out


@pytest.mark.parametrize("popup", _POPUPS)
def test_popup_opens_on_the_test_window_monitor(two_screen_run, popup):
    info = two_screen_run[popup]
    assert info["screen"] == "right"
    assert info["inside"]
    assert max(info["offset"]) <= 2  # centered on the test window


def test_popup_without_open_test_window_follows_design(two_screen_run):
    assert two_screen_run["no_opener"] == "left"
    assert two_screen_run["closed_opener"] == "left"
