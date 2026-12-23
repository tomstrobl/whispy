"""Offscreen tests: an interrupt or an error ends the screen that is shown.

The stop button of a notebook sends ``SIGINT`` to the kernel. The first half
of this file sends a real one while a real blocking window waits. That could
stop pytest itself, so these scenarios run in a Python process of their own:
``python tests/test_interrupt.py <scenario>`` prints its findings as JSON. A
scenario that hangs is ended by a watchdog and fails the test.

The second half checks that closing a shared host ends the trial shown in it:
timers, playback and the application-level key filter.
"""
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pandas as pd
import pytest
from conftest import CONFIGS, REPO, StubHandler
from PyQt6.QtCore import QEvent, Qt, QTimer
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QApplication, QLineEdit

import whispy
from whispy.ui import (
    ABX, DragAndDropMUSHRA, ExperimentHost, InfoWindow, NAFC, ParticipantID,
    Questionnaire, ScaleTest)
from whispy.ui.base import _BaseUIWindow, ensure_qapplication
from whispy.utils import ResultsAutosaver, read_config

WATCHDOG_S = 120  # a busy computer once needed 24 s only to load the fonts


# ------------------------------------------------------- one builder per UI
def _test_ui(cls, config_name, config_key, build_screens, handlers, **ui):
    """Return a function that shows the first screen of a shipped config."""
    def show(**kwargs):
        config = read_config(str(CONFIGS / config_name))
        handler = StubHandler(list(config["SoundDevice"]))
        handlers.append(handler)
        for key, value in ui.items():
            config["test"][key] = value
        return cls(screen=build_screens(config), stimuli_handler=handler,
                   **{config_key: config}, **kwargs)
    return show


def ui_builders(handlers):
    """Every blocking window of whispy as ``name -> show(**kwargs)``."""
    return {
        "InfoWindow": lambda **kw: InfoWindow("hi", **kw),
        "ParticipantID": lambda **kw: ParticipantID(**kw),
        "Questionnaire": lambda **kw: Questionnaire(**kw),
        "ABX": _test_ui(
            ABX, "abx.yml", "abx_config",
            lambda cfg: whispy.abx_screens(cfg)[0], handlers),
        "NAFC": _test_ui(
            NAFC, "staircase_n_afc.yml", "n_afc_config",
            lambda cfg: whispy.staircase_screen(cfg, cfg["trial"]["levels"][0]),
            handlers, autoplay=True, autoplay_gap=0.0),
        "ScaleTest": _test_ui(
            ScaleTest, "scale_testing.yml", "scale_test_config",
            lambda cfg: whispy.scale_test_screens(cfg)[0], handlers),
        "DragAndDropMUSHRA": _test_ui(
            DragAndDropMUSHRA, "drag_and_drop_mushra.yml",
            "drag_and_drop_mushra",
            lambda cfg: whispy.mushra_screens(cfg)[0], handlers),
    }


TEST_UIS = ["ABX", "NAFC", "ScaleTest", "DragAndDropMUSHRA"]


# ----------------------------------- scenarios, each in a process of its own
def _interrupt_when_waiting(sent):
    """Send SIGINT shortly after the next event loop has started.

    The timer fires only inside a running loop. The signal then comes from a
    thread, when the main thread is back in Qt and runs no Python code.
    """
    def send():
        time.sleep(0.2)
        sent.append(time.monotonic())
        signal.raise_signal(signal.SIGINT)

    QTimer.singleShot(0, lambda: threading.Thread(target=send).start())


def _visible_windows():
    return [type(w).__name__ for w in QApplication.topLevelWidgets()
            if w.isVisible()]


def scenario_every_window():
    findings = {}
    handlers = []
    for name, show in ui_builders(handlers).items():
        for shared in (False, True):
            handlers.clear()
            sent = []
            host = ExperimentHost() if shared else None
            _interrupt_when_waiting(sent)
            try:
                show(blocking=True, parent=host)
                raised = None
            except KeyboardInterrupt as error:
                raised = type(error).__name__
            delay = time.monotonic() - sent[0]
            findings[f"{name} {'in a host' if shared else 'alone'}"] = {
                "raised": raised,
                "fast": delay < 2.0,
                "visible": _visible_windows(),
                "handler_restored":
                    signal.getsignal(signal.SIGINT) is signal.default_int_handler,
                "playback_stopped": all(h.stops for h in handlers),
            }
    return findings


def scenario_run():
    """Two answered ABX trials, then an interrupt during the third."""
    config = read_config(str(CONFIGS / "abx.yml"))
    handler = StubHandler(list(config["SoundDevice"]))
    autosaver = ResultsAutosaver("abx", results_dir=os.environ["RESULTS_DIR"])
    host = ExperimentHost()
    wait = _BaseUIWindow.wait_until_closed
    trials, sent = [], []

    def answer_two_trials(window):
        trials.append(window)
        if len(trials) <= 2:
            for label in ("A", "B", "X"):
                window._on_play_clicked(label)
            window._on_answer_clicked("A")
            QTimer.singleShot(0, window._on_submit_clicked)
        else:
            _interrupt_when_waiting(sent)
        return wait(window)

    _BaseUIWindow.wait_until_closed = answer_two_trials
    try:
        whispy.run_abx(whispy.abx_screens(config), handler, config,
                       parent=host, after_trial=autosaver.save)
        partial = None
    except KeyboardInterrupt as error:
        partial = len(error.partial_results)
    return {"trials_shown": len(trials), "partial_rows": partial,
            "saved_rows": len(pd.read_csv(autosaver.path)),
            "visible": _visible_windows(),
            "key_filter": trials[-1]._key_filter_installed}


def scenario_nested():
    """A window that a callback opens during the wait of another one."""
    sys.excepthook = lambda *_: None  # as in a kernel: PyQt does not abort
    outer = InfoWindow("outer", blocking=False)
    sent = []

    def open_inner():
        _interrupt_when_waiting(sent)
        InfoWindow("inner", blocking=True)

    QTimer.singleShot(0, open_inner)
    try:
        outer.wait_until_closed()
        raised = None
    except KeyboardInterrupt:
        raised = "KeyboardInterrupt"
    return {"raised": raised, "visible": _visible_windows(),
            "handler_restored":
                signal.getsignal(signal.SIGINT) is signal.default_int_handler}


def run_scenario(name, **env):
    paths = os.pathsep.join([str(REPO), str(REPO / "tests")])
    done = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), name],
        env={**os.environ, "PYTHONPATH": paths, **env},
        capture_output=True, text=True, timeout=WATCHDOG_S + 30)
    assert done.returncode == 0, done.stderr[-3000:]
    return json.loads(done.stdout.splitlines()[-1])


# --------------------------------------------------------- a real interrupt
def test_an_interrupt_ends_every_blocking_window():
    findings = run_scenario("every_window")
    assert len(findings) == 14
    expected = {"raised": "KeyboardInterrupt", "fast": True, "visible": [],
                "handler_restored": True, "playback_stopped": True}
    assert findings == {name: expected for name in findings}


def test_an_interrupted_run_keeps_the_completed_trials(tmp_path):
    findings = run_scenario("run", RESULTS_DIR=str(tmp_path))
    assert findings == {"trials_shown": 3, "partial_rows": 2, "saved_rows": 2,
                        "visible": [], "key_filter": False}


def test_an_interrupt_ends_nested_waits():
    assert run_scenario("nested") == {
        "raised": "KeyboardInterrupt", "visible": [], "handler_restored": True}


@pytest.mark.parametrize("handler", [
    signal.default_int_handler, signal.SIG_IGN, lambda *_: None],
    ids=["python", "ignored", "custom"])
def test_the_interrupt_handler_is_put_back_after_a_wait(pump, handler):
    ensure_qapplication()
    during = []
    before = signal.signal(signal.SIGINT, handler)
    try:
        info = InfoWindow("hi", blocking=False)

        def submit():
            during.append(signal.getsignal(signal.SIGINT))
            info.continue_button.click()

        QTimer.singleShot(0, submit)
        assert info.wait_until_closed() is True
        after = signal.getsignal(signal.SIGINT)
    finally:
        signal.signal(signal.SIGINT, before)
    assert after is handler or after == handler
    # an ignored interrupt stays ignored, any other handler is replaced
    assert (during[0] == handler) is (handler == signal.SIG_IGN)


# --------------------------------------------- closing the host ends its trial
def _is_ended(ui):
    timers = [ui, *([ui.drag_area] if isinstance(ui, DragAndDropMUSHRA) else [])]
    return (not ui._key_filter_installed and not any(
        timer.isActive() for owner in timers for timer in owner.findChildren(QTimer)))


@pytest.mark.parametrize("name", TEST_UIS)
def test_closing_the_host_ends_the_trial_in_it(name, pump):
    handlers = []
    host = ExperimentHost()
    ui = ui_builders(handlers)[name](blocking=False, parent=host)
    pump()
    assert not _is_ended(ui)

    host.close()
    pump()

    assert _is_ended(ui)
    assert handlers[0].stops > 0
    assert not ui.released  # an ended trial is not an answered one


@pytest.mark.parametrize("name", TEST_UIS)
def test_a_trial_built_in_a_closed_host_is_ended_by_close(name, pump):
    host = ExperimentHost()
    host.close()
    ui = ui_builders([])[name](blocking=False, parent=host)
    host.close()
    pump()
    assert _is_ended(ui)


def test_a_half_built_trial_does_not_stop_the_close(pump):
    host = ExperimentHost()
    with pytest.raises(KeyError):
        DragAndDropMUSHRA(screen={"attribute": "unknown"},
                          stimuli_handler=StubHandler([]), parent=host)
    host.close()
    pump()
    assert not host.isVisible()


@pytest.mark.parametrize("test", ["abx", "staircase"])
def test_after_an_error_in_a_run_the_next_window_gets_its_keys(
        test, monkeypatch, pump):
    trials = []

    def fail(window):
        trials.append(window)
        pump()
        raise RuntimeError("stop")

    monkeypatch.setattr(_BaseUIWindow, "wait_until_closed", fail)
    path = str(CONFIGS / ("abx.yml" if test == "abx" else "staircase_n_afc.yml"))
    config = read_config(path)
    handler = StubHandler(list(config["SoundDevice"]))
    host = ExperimentHost()
    with pytest.raises(RuntimeError, match="stop"):
        if test == "abx":
            whispy.run_abx(
                whispy.abx_screens(config), handler, config, parent=host)
        else:
            whispy.run_staircase(whispy.Staircase.from_config(config), handler,
                                 config, parent=host)
    assert handler.stops > 0
    plays = len(handler.plays)

    host = ExperimentHost()
    questionnaire = Questionnaire(blocking=False, parent=host)
    pump()
    field = questionnaire.findChild(QLineEdit) or host.findChild(QLineEdit)
    for character in "ab12x":
        QApplication.sendEvent(field, QKeyEvent(
            QEvent.Type.KeyPress, ord(character.upper()),
            Qt.KeyboardModifier.NoModifier, character))
    host.close()
    pump()
    assert field.text() == "ab12x"
    assert len(handler.plays) == plays


if __name__ == "__main__":
    import faulthandler

    faulthandler.dump_traceback_later(WATCHDOG_S, exit=True)
    # a process started in the background of a shell may ignore SIGINT
    signal.signal(signal.SIGINT, signal.default_int_handler)
    ensure_qapplication()
    print(json.dumps(globals()[f"scenario_{sys.argv[1]}"]()))
