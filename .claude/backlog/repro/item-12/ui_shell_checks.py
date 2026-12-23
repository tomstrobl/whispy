"""Checks of the UI shell (base.py, experiment_host.py, info_window.py).

Run from the repo root, one section per run:

    conda run -n whispy python .claude/backlog/repro/item-12/ui_shell_checks.py <section>

Sections: closed_host, reused_host, popup_screen, popup_stack, popup_enter,
degenerate, degenerate_real, info_fit, info_long

Two monitors are simulated with the offscreen Qt platform: "left" (primary,
1920 x 1080 at x=0) and "right" (1280 x 720 at x=1920). No real window opens.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tests"))

screens = {"screens": [
    {"name": "left", "x": 0, "y": 0, "width": 1920, "height": 1080,
     "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1},
    {"name": "right", "x": 1920, "y": 0, "width": 1280, "height": 720,
     "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1}]}
config_file = Path(tempfile.mkdtemp()) / "screens.json"
config_file.write_text(json.dumps(screens))
os.environ["QT_QPA_PLATFORM"] = f"offscreen:configfile={config_file}"

from PyQt6.QtCore import QTimer  # noqa: E402
from PyQt6.QtWidgets import QApplication, QMainWindow, QWidget  # noqa: E402

import whispy  # noqa: E402
from conftest import StubHandler  # noqa: E402
from whispy.ui import ABX, NAFC, ExperimentHost, InfoWindow  # noqa: E402
from whispy.ui import info_window as info_window_module  # noqa: E402
from whispy.ui.base import (  # noqa: E402
    _BaseUIWindow, build_progress_widget, ensure_qapplication)
from whispy.utils import read_config  # noqa: E402


def pump(n=5):
    for _ in range(n):
        QApplication.processEvents()


def screen_name(widget):
    return QWidget.screen(widget).name()


def closed_host():
    """debug=True: the close button of the window is clicked in trial 1."""
    ensure_qapplication()
    QTimer.singleShot(20000, lambda: os._exit(3))  # never hang
    cfg = read_config(str(REPO / "configs" / "abx.yml"))
    trials = whispy.abx_screens(cfg)
    handler = StubHandler(list(cfg["SoundDevice"]))
    host = ExperimentHost(design=cfg.get("ui"), debug=True)
    pump()
    saves = []
    # what the close button does: a plain close of the window
    QTimer.singleShot(100, lambda: QMainWindow.close(host))
    results = whispy.run_abx(
        trials, handler, cfg, parent=host, debug=True,
        after_trial=lambda r: saves.append(len(r)))
    print("trials in the run          :", len(trials))
    print("window visible after close :", host.isVisible())
    print("rows returned              :", len(results))
    print("rows with an answer        :", int(results["selected"].notna().sum()))
    print("rows counted as wrong      :", int((results["correct_bool"] == False).sum()))  # noqa: E712
    print("after_trial (autosave) calls:", len(saves))
    print("stimuli played             :", len(handler.plays))
    print(results[["a", "b", "x", "selected", "correct_bool", "rt"]].head(3))

    cfg = read_config(str(REPO / "configs" / "staircase_n_afc.yml"))
    handler = StubHandler(list(cfg["SoundDevice"]))
    host = ExperimentHost(design=cfg.get("ui"), debug=True)
    pump()
    staircase = whispy.Staircase.from_config(cfg)
    QTimer.singleShot(100, lambda: QMainWindow.close(host))
    whispy.run_staircase(staircase, handler, cfg, parent=host, debug=True)
    track = staircase.get_results()
    print("staircase rows             :", len(track),
          "| correct:", int(track["correct"].sum()),
          "| reversals:", int(track["reversal"].sum()),
          "| last level:", track["level"].iloc[-1])


def popup_screen():
    """The test runs on monitor "right"; where does the gate popup open?"""
    cfg = read_config(str(REPO / "configs" / "staircase_n_afc.yml"))
    cfg["ui"] = dict(cfg["ui"], screen="right")
    host = ExperimentHost(design=cfg["ui"])
    pump()
    print("host is on                 :", screen_name(host),
          host.geometry().getRect())
    nafc = NAFC(screen=whispy.Staircase.from_config(cfg).next_screen(),
                stimuli_handler=StubHandler(list(cfg["SoundDevice"])),
                n_afc_config=cfg, blocking=False, parent=host)
    pump()
    nafc._selected = 0
    nafc._show_listen_hint()
    pump()
    popup = nafc._popup
    print("gate popup is on           :", screen_name(popup),
          popup.geometry().getRect())
    print("popup inside the host      :",
          host.geometry().contains(popup.geometry().center()))
    popup._on_continue_clicked()
    host.close()


def popup_stack():
    """Submit five times with the gate closed, then end the experiment."""
    cfg = read_config(str(REPO / "configs" / "staircase_n_afc.yml"))
    host = ExperimentHost(design=cfg["ui"])
    nafc = NAFC(screen=whispy.Staircase.from_config(cfg).next_screen(),
                stimuli_handler=StubHandler(list(cfg["SoundDevice"])),
                n_afc_config=cfg, blocking=False, parent=host)
    pump()
    for _ in range(5):
        nafc._show_listen_hint()
        pump()
    popups = [w for w in QApplication.topLevelWidgets()
              if isinstance(w, InfoWindow) and w.isVisible()]
    print("popups open after 5 refused submits:", len(popups))
    print("their positions            :", {p.pos().x() for p in popups},
          {p.pos().y() for p in popups})
    nafc.unblock()
    host.close()
    pump()
    popups = [w for w in QApplication.topLevelWidgets()
              if isinstance(w, InfoWindow) and w.isVisible()]
    print("host visible after close() :", host.isVisible())
    print("popups still open          :", len(popups))
    print("kept in _orphaned_windows  :", len(info_window_module._orphaned_windows))
    ok = [p.close() for p in popups]  # the documented close()
    pump()
    print("visible after popup.close():",
          sum(p.isVisible() for p in popups), ok[:1])


def reused_host():
    """debug=False: a test cell is run again after the host was closed."""
    ensure_qapplication()
    QTimer.singleShot(20000, lambda: os._exit(3))  # never hang
    cfg = read_config(str(REPO / "configs" / "abx.yml"))
    trials = whispy.abx_screens(cfg)
    handler = StubHandler(list(cfg["SoundDevice"]))
    host = ExperimentHost(design=cfg.get("ui"))
    pump()
    host.close()  # what the thank-you cell does
    pump()
    saves = []
    results = whispy.run_abx(trials, handler, cfg, parent=host,
                             after_trial=lambda r: saves.append(len(r)))
    print("rows returned              :", len(results), "of", len(trials))
    print("rows with an answer        :", int(results["selected"].notna().sum()))
    print("autosave calls             :", len(saves))
    print("window visible             :", host.isVisible())
    try:
        print(whispy.abx_summary(results))
    except Exception as error:
        print("abx_summary:", type(error).__name__, error)


def popup_enter():
    """The participant presses Enter to dismiss the gate popup."""
    from PyQt6.QtCore import QEvent, Qt
    from PyQt6.QtGui import QKeyEvent
    cfg = read_config(str(REPO / "configs" / "staircase_n_afc.yml"))
    host = ExperimentHost(design=cfg["ui"])
    nafc = NAFC(screen=whispy.Staircase.from_config(cfg).next_screen(),
                stimuli_handler=StubHandler(list(cfg["SoundDevice"])),
                n_afc_config=cfg, blocking=False, parent=host)
    pump()
    # select interval 1 only, so the gate (every interval heard) stays closed
    nafc._on_choice_clicked(nafc._choices[0], nafc._choice_buttons[0])

    def visible_popups():
        return [w for w in QApplication.topLevelWidgets()
                if isinstance(w, InfoWindow) and w.isVisible()]

    def press_enter(target):
        QApplication.sendEvent(target, QKeyEvent(
            QEvent.Type.KeyPress, Qt.Key.Key_Return,
            Qt.KeyboardModifier.NoModifier))
        pump()

    press_enter(host)
    print("popups after Enter on the test    :", len(visible_popups()))
    for i in range(4):
        if not visible_popups():
            break
        press_enter(visible_popups()[-1].continue_button)
        print(f"popups after Enter on the popup #{i + 1}:", len(visible_popups()))
    for popup in visible_popups():
        popup.close()
    nafc.unblock()
    host.close()


def degenerate_real():
    """Bad values of shared layout keys, through the real run function."""
    ensure_qapplication()
    QTimer.singleShot(20000, lambda: os._exit(3))
    base = read_config(str(REPO / "configs" / "staircase_n_afc.yml"))
    for key, value in (("content_area_size", {"x": 75, "y": 80}),
                       ("window_size", [float("inf"), 600]),
                       ("window_size", [1e12, 600]),
                       ("content_area_size", "wide"),
                       ("window_size", "big")):
        cfg = dict(base, ui=dict(base["ui"], **{key: value}))
        staircase = whispy.Staircase.from_config(cfg)  # load time: accepts
        handler = StubHandler(list(cfg["SoundDevice"]))
        try:
            whispy.run_staircase(
                staircase, handler, cfg,
                run_trial=lambda screen, parent: (NAFC(
                    screen=screen, stimuli_handler=handler, n_afc_config=cfg,
                    blocking=False, parent=parent), True)[1])
            print(f"{key}: {value!r}: runs, {len(staircase.get_results())} trials")
        except Exception as error:
            print(f"{key}: {value!r}: {type(error).__name__}: {error}")


def info_fit():
    """Does an InfoWindow in a fullscreen host stay inside the host?"""
    design = {"screen": "right"}
    texts = {
        "welcome.yml": None,
        "60 short lines": "\n".join(f"line {i}" for i in range(60)),
        "one line of 3000 characters": "word " * 600,
        "heading + 40 paragraphs": "# Title\n\n" + "\n\n".join(
            ["A paragraph of text for the participant."] * 40),
    }
    welcome = read_config(str(REPO / "configs" / "welcome.yml"))
    print("welcome.yml keys:", list(welcome) if isinstance(welcome, dict) else type(welcome))
    for name, text in texts.items():
        if text is None:
            text = next((v for v in welcome.values() if isinstance(v, str) and len(v) > 40), "x") \
                if isinstance(welcome, dict) else "x"
        host = ExperimentHost(design=design)
        pump()
        before = (host.width(), host.height())
        info = InfoWindow(text, blocking=False, parent=host)
        pump()
        hint = host.centralWidget().minimumSizeHint()
        button = info.continue_button
        bottom = button.mapTo(host, button.rect().bottomRight())
        print(f"{name}: host {before} -> {(host.width(), host.height())},"
              f" fullscreen {host.isFullScreen()}, content min"
              f" {hint.width()} x {hint.height()}, Continue bottom-right"
              f" at ({bottom.x()}, {bottom.y()}),"
              f" v-scroll {info._scroll_area.verticalScrollBarPolicy().name},"
              f" label {info.info_label.width()} x {info.info_label.height()},"
              f" view {info._scroll_area.width()} x {info._scroll_area.height()}")
        host.close()
        pump()


def info_long():
    """A welcome text whose sentence is one long line (YAML `>` or a long `|` line)."""
    sentence = ("In this experiment you will hear short sounds and rate how "
                "natural they sound to you, on a scale from very unnatural to "
                "very natural, and there are no right or wrong answers, so "
                "please answer as you hear it and take a break when you need one.")
    for monitor in ("left", "right"):
        for n in (100, 150, 200, len(sentence)):
            text = "# Welcome!\n\n" + sentence[:n] + "\n\nClick **Continue**."
            host = ExperimentHost(design={"screen": monitor})
            pump()
            info = InfoWindow(text, blocking=False, parent=host)
            pump()
            label, view = info.info_label, info._scroll_area
            hbar = view.horizontalScrollBar()
            print(f"{monitor} {host.width()} px, sentence of {n} characters:"
                  f" text {label.width()} px wide, visible {view.viewport().width()} px,"
                  f" hidden to the right {max(0, label.width() - view.viewport().width())} px,"
                  f" horizontal scroll range {hbar.maximum()},"
                  f" text height {label.height()} (one-line layout needs {label.sizeHint().height()})")
            host.close()
            pump()


def degenerate():
    ensure_qapplication()
    cases = {
        "window_size [.inf, 600]": lambda: ExperimentHost(
            design={"window_size": [float("inf"), 600]}).close(),
        "window_size [1e12, 600]": lambda: ExperimentHost(
            design={"window_size": [1e12, 600]}).close(),
        "window_size [-5, -5]": lambda: ExperimentHost(
            design={"window_size": [-5, -5]}).close(),
        "window_size (800, 600) tuple": lambda: print(
            "   ->", _BaseUIWindow._resolve_window_size(
                ExperimentHost(design={"window_size": [300, 300]}),
                (800, 600), fallback=(1000, 700))),
        "content_area_size {x: 75, y: 80}": lambda: print(
            "   ->", _BaseUIWindow._resolve_area_size(
                (1000, 800), {"x": 75, "y": 80},
                min_size=(100, 100), reserved=(0, 0))),
        "content_area_size '75'": lambda: print(
            "   ->", _BaseUIWindow._resolve_area_size(
                (1000, 800), "75", min_size=(100, 100), reserved=(0, 0))),
        "progress total 2**31": lambda: build_progress_widget(
            {"current": 1, "total": 2 ** 31}),
        "progress '12'": lambda: print(
            "   ->", build_progress_widget("12").findChild(
                __import__("PyQt6.QtWidgets").QtWidgets.QLabel).text()),
        "InfoWindow(5)": lambda: InfoWindow(5, blocking=False).close(),
        "InfoWindow('')": lambda: InfoWindow("", blocking=False).close(),
        "screen 1.0": lambda: print(
            "   ->", whispy.ui.base.resolve_screen(1.0).name()),
        "screen '1'": lambda: print(
            "   ->", whispy.ui.base.resolve_screen("1").name()),
        "screen 'RIGHT '": lambda: print(
            "   ->", whispy.ui.base.resolve_screen("RIGHT ").name()),
    }
    for name, call in cases.items():
        try:
            call()
            print(f"{name}: no error")
        except Exception as error:
            print(f"{name}: {type(error).__name__}: {error}")


if __name__ == "__main__":
    {"closed_host": closed_host, "popup_screen": popup_screen,
     "popup_stack": popup_stack, "degenerate": degenerate,
     "reused_host": reused_host, "popup_enter": popup_enter,
     "degenerate_real": degenerate_real, "info_fit": info_fit, "info_long": info_long}[sys.argv[1]]()
