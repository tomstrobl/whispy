"""Offscreen tests for the shared ExperimentHost window.

The full-experiment notebooks open one ``ExperimentHost`` and pass it as
``parent=`` to every UI, which swaps its content into that window instead of
opening its own — so participants never see the desktop between screens.
These tests drive that whole chain headlessly.
"""
import gc
import weakref

import pytest
from PyQt6 import sip
from PyQt6.QtCore import QEvent, QObject, QTimer
from PyQt6.QtWidgets import QApplication

import whispy
from whispy.ui import (
    ABX, DragAndDropMUSHRA, ExperimentHost, InfoWindow, NAFC, Questionnaire,
    ScaleTest,
)
from whispy.ui.base import ensure_qapplication, resolve_screen
from whispy.utils import read_config


@pytest.fixture
def host(pump):
    h = ExperimentHost()
    pump()
    yield h
    if h.isVisible():
        h.close()
        pump()


def test_host_opens_visible_and_sized(host):
    assert host.isVisible()
    assert host.width() > 400 and host.height() > 300


def test_host_close_actually_closes(host, pump):
    host.close()
    pump()
    assert not host.isVisible()


def test_full_experiment_chain_shares_one_window(
        host, pump, configs, stub_handler_cls):
    """welcome → consent → ABX → NAFC → ScaleTest → MUSHRA → thanks,
    all inside one OS window that never closes in between."""
    win_id = int(host.effectiveWinId())

    # --- welcome ---------------------------------------------------------
    welcome = read_config(str(configs / "welcome.yml"))["ui"]
    info = InfoWindow(welcome["message"], parent=host, blocking=False)
    pump()
    assert host.centralWidget() is not None
    info.continue_button.click()
    pump()
    assert host.isVisible()

    # --- consent questionnaire ---------------------------------------------
    consent = Questionnaire(
        questionnaire=str(configs / "questionnaires" / "questionnaire_consent.yml"),
        blocking=False, debug=True, parent=host)
    pump()
    assert host.isVisible()
    assert len(consent.get_results()) > 0
    consent.main.continueClicked.emit()  # debug=True skips required answers
    pump()
    assert host.isVisible()

    # --- one ABX trial --------------------------------------------------------
    abx = ABX(screen={"a": "ref", "b": "proc", "x": "ref", "task": "t",
                      "block": 0, "section": 0, "trial_id": 1,
                      "block_name": "b", "section_name": "s"},
              stimuli_handler=stub_handler_cls(["ref", "proc"]),
              abx_config=str(configs / "abx.yml"), blocking=False, parent=host)
    pump()
    for label in ("A", "B", "X"):
        abx._on_play_clicked(label)
        pump()
    abx._on_answer_clicked("A")
    abx._on_submit_clicked()
    pump()
    assert host.isVisible()
    assert len(abx.get_results()) == 1

    # --- one N-AFC trial ---------------------------------------------------------
    nafc = NAFC(screen={"test": ["ref", "proc", "proc2"], "correct": "proc",
                        "task": "t", "block": 0, "section": 0, "trial_id": 1,
                        "block_name": "b", "section_name": "s"},
                stimuli_handler=stub_handler_cls(["ref", "proc", "proc2"]),
                n_afc_config=str(configs / "staircase_n_afc.yml"),
                blocking=False, parent=host)
    pump()
    nafc._on_choice_clicked("ref", nafc._choice_buttons[0])
    nafc._listened = set(nafc._choice_buttons)
    pump()
    nafc._on_submit_clicked()
    pump()
    assert host.isVisible()
    assert len(nafc.get_results()) == 1

    # --- one ScaleTest screen -------------------------------------------------------
    scale_cfg = read_config(str(configs / "scale_testing.yml"))
    stim_ids = list(scale_cfg["SoundDevice"].keys())
    scale = ScaleTest(screen={"stimulus": stim_ids[0],
                              "task": scale_cfg["trial"]["task"],
                              "block": 0, "section": 0, "trial_id": 1,
                              "block_name": "b", "section_name": "s"},
                      stimuli_handler=stub_handler_cls(stim_ids),
                      scale_test_config=str(configs / "scale_testing.yml"),
                      blocking=False, debug=True, parent=host)
    pump()
    assert host.isVisible()
    scale._on_submit_clicked()  # debug=True bypasses completeness checks
    pump()

    # --- one MUSHRA screen ---------------------------------------------------------
    mushra_cfg = read_config(str(configs / "drag_and_drop_mushra.yml"))
    screen = whispy.mushra_screens(mushra_cfg)[0]
    ids = [screen["reference"]] + list(screen["test"])
    mushra = DragAndDropMUSHRA(screen=screen,
                               stimuli_handler=stub_handler_cls(ids),
                               drag_and_drop_mushra=mushra_cfg,
                               blocking=False, debug=True, parent=host)
    pump()
    assert host.isVisible()
    mushra._on_continue_clicked()  # debug=True bypasses the listen-to-all rule
    pump()

    # --- thanks --------------------------------------------------------------------
    thanks = read_config(str(configs / "thanks.yml"))["ui"]
    info2 = InfoWindow(thanks["message"], parent=host, blocking=False)
    pump()
    info2.continue_button.click()
    pump()

    assert host.isVisible()
    assert int(host.effectiveWinId()) == win_id  # same OS window throughout

    host.close()
    pump()
    assert not host.isVisible()


def test_resolve_screen_is_failsafe(pump):
    """Invalid screen settings must fall back to the primary screen."""
    from PyQt6.QtWidgets import QApplication

    primary = QApplication.primaryScreen()
    for setting in (None, "", "primary", "no such monitor", 99, -1, True, 3.5):
        assert resolve_screen(setting) is not None
    assert resolve_screen("no such monitor") is primary
    assert resolve_screen(99) is primary


# --- a second host, e.g. the welcome cell of a notebook run again ------------
def open_hosts():
    return [w for w in QApplication.topLevelWidgets()
            if isinstance(w, ExperimentHost) and w.isVisible()]


@pytest.fixture
def closes(pump):
    """Close the windows that this test, or one before it, left open."""
    def close_all():
        for window in QApplication.topLevelWidgets():
            if window.isVisible():
                window._allow_close = True
                window.close()
        pump()

    ensure_qapplication()
    close_all()
    yield
    close_all()


def abx_trial(host, configs, handler, **kwargs):
    return ABX(screen={"a": "ref", "b": "proc", "x": "ref", "task": "t"},
               stimuli_handler=handler, abx_config=str(configs / "abx.yml"),
               parent=host, **kwargs)


def test_the_welcome_cell_run_twice_leaves_no_window(closes, pump):
    for _ in range(2):
        host = ExperimentHost()
        InfoWindow("welcome", parent=host, blocking=False)
        pump()
    assert open_hosts() == [host]
    host.close()
    pump()
    assert open_hosts() == []


def test_a_new_host_ends_the_unanswered_trial_of_the_earlier_one(
        closes, configs, stub_handler_cls, pump):
    first = ExperimentHost()
    handler = stub_handler_cls(["ref", "proc"])
    trial = abx_trial(first, configs, handler, blocking=False)
    trial._on_play_clicked("A")
    trial._on_answer_clicked("A")
    trial._on_submit_clicked()  # refused: the hint opens
    popup = trial._popup
    assert popup.isVisible() and handler.stops == 0

    second = ExperimentHost()
    pump()
    assert open_hosts() == [second]
    assert handler.stops >= 1
    assert not trial._key_filter_installed
    assert not popup.isVisible()
    assert not trial.released and trial.get_results()["rt"].isna().all()


def test_a_new_host_ends_a_run_that_waits_in_the_earlier_one(
        closes, configs, stub_handler_cls):
    first = ExperimentHost()
    handler = stub_handler_cls(["ref", "proc"])
    opened, late = [], []
    QTimer.singleShot(50, lambda: opened.append(ExperimentHost()))
    # a loop that nothing ended fails the test, it does not hang
    guard = QTimer()
    guard.setSingleShot(True)
    guard.timeout.connect(lambda: (late.append(True), first.close()))
    guard.start(5000)
    with pytest.raises(whispy.WindowClosedError):
        whispy.run_abx([{"a": "ref", "b": "proc", "x": "ref", "task": "t"}],
                       handler, str(configs / "abx.yml"), parent=first)
    guard.stop()
    assert not late
    assert open_hosts() == opened


def test_replacing_a_host_does_not_end_the_application(closes, pump):
    """The new host is open first: Qt ends an application whose last window
    closes, and the participant would see the desktop."""
    first = ExperimentHost()
    pump()
    app = QApplication.instance()
    opened, hosts_at_close, steps = [], [], []

    class Watch(QObject):
        def eventFilter(self, obj, event):
            if (event.type() == QEvent.Type.Close
                    and isinstance(obj, ExperimentHost)):
                hosts_at_close.append(len(open_hosts()))
            return False

    def close_the_second():
        steps.append("still running")
        opened[0].close()

    watch = Watch()
    app.installEventFilter(watch)
    QTimer.singleShot(0, lambda: opened.append(ExperimentHost()))
    QTimer.singleShot(100, close_the_second)
    guard = QTimer()
    guard.setSingleShot(True)
    guard.timeout.connect(lambda: (steps.append("guard"), app.quit()))
    guard.start(5000)
    try:
        app.exec()
    finally:
        guard.stop()
        app.removeEventFilter(watch)
    assert not first.isVisible()
    assert hosts_at_close == [2, 1]
    # the last window did end it, so the check above can fail
    assert steps == ["still running"]


@pytest.mark.parametrize("end", ["closed", "collected", "deleted by Qt"])
def test_a_new_host_opens_after_an_earlier_one_is_gone(closes, pump, end):
    first = ExperimentHost()
    pump()
    if end == "closed":
        first.close()
    elif end == "deleted by Qt":
        sip.delete(first)
    else:
        gone = weakref.ref(first)
        del first
        gc.collect()
        assert gone() is None  # nothing kept it, or its sounds, alive
    pump()
    second = ExperimentHost()
    pump()
    assert open_hosts() == [second]


def test_replacing_hosts_survives_a_garbage_collection_at_a_focus_change(
        closes, pump):
    """A window freed while the focus moves away from it crashes Python."""
    class Collect(QObject):
        def eventFilter(self, obj, event):
            if event.type() in (
                    QEvent.Type.FocusIn, QEvent.Type.FocusOut,
                    QEvent.Type.FocusAboutToChange,
                    QEvent.Type.WindowActivate,
                    QEvent.Type.WindowDeactivate):
                gc.collect()
            return False

    app = QApplication.instance()
    collect = Collect()
    app.installEventFilter(collect)
    gc.freeze()  # look only at the objects made from here on: much faster
    try:
        for _ in range(12):  # more than are kept in _recently_closed
            host = ExperimentHost()
            InfoWindow("welcome", parent=host, blocking=False)
            pump()
        assert open_hosts() == [host]
    finally:
        gc.unfreeze()
        app.removeEventFilter(collect)
