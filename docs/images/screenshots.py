#!/usr/bin/env python3
"""Writes the screenshots of the README: screen-<name>.png.

    cd docs/images && python screenshots.py

Every picture is the real window, built from the real config in ``configs/``
and answered as a participant would (through the same handlers as the tests).
No sound is played and no window opens: Qt draws into a picture.
The tests are shown as the full window. The questionnaire and the participant
id window are shown as a part of the window with the same proportions, so
their text is as large in the README as that of a test.
Run this again after a change to a window or to ``configs/design.yml``.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))

# The simulated monitor: every window is fullscreen on it, as in an experiment.
# It is 1280 x 800 to the windows, drawn at twice that many pixels so the
# picture is sharp.
SCALE = 2
MONITOR = {"screens": [{"name": "Monitor", "x": 0, "y": 0,
                        "width": 1280 * SCALE, "height": 800 * SCALE,
                        "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1}]}
_monitor_file = Path(tempfile.mkdtemp()) / "monitor.json"
_monitor_file.write_text(json.dumps(MONITOR))
os.environ["QT_QPA_PLATFORM"] = f"offscreen:configfile={_monitor_file}"
os.environ["QT_SCALE_FACTOR"] = str(SCALE)

from PyQt6.QtCore import QPoint, QPointF, QRect  # noqa: E402
from PyQt6.QtWidgets import (QApplication, QCheckBox, QLabel,  # noqa: E402
                             QLineEdit, QRadioButton, QScrollArea, QWidget)

import whispy  # noqa: E402
from whispy.interfaces import StimuliHandler  # noqa: E402
from whispy.ui import (ABX, NAFC, DragAndDropMUSHRA, ExperimentHost,  # noqa: E402
                       ParticipantID, Questionnaire, ScaleTest)
from whispy.ui.base import ensure_qapplication  # noqa: E402
from whispy.utils import read_config  # noqa: E402

CONFIGS = REPO / "configs"


class _Silent(StimuliHandler):
    """A handler that plays nothing."""

    def __init__(self):
        self.stimuli = {}
        self.loop = False

    def play(self, stimulus):
        pass

    def stop(self, stimulus=None):
        pass


def config(name):
    """A config from ``configs/``, unchanged."""
    return read_config(str(CONFIGS / name))


def pump():
    for _ in range(5):
        QApplication.processEvents()


def save(host, name, part=None):
    """Write the window as ``screen-<name>.png``, or only the rectangle
    ``part`` of it (in the window's own pixels)."""
    pump()
    path = HERE / f"screen-{name}.png"
    picture = host.grab() if part is None else host.grab(part)
    picture.save(str(path))
    print("wrote", path.relative_to(REPO))


# The questionnaire and the participant id window do not make their text larger
# with the window, as the tests do, so in a picture of the full window their
# text is small. Their pictures are a part of the window with the proportions
# of the window: the same format as the other pictures, with larger content.

def _rows(host, inside, kinds):
    """Top and bottom, in the window's pixels, of the visible widgets of the
    given ``kinds`` in the widget ``inside``, from the top down."""
    rows = []
    for widget in inside.findChildren(QWidget):
        if isinstance(widget, kinds) and widget.isVisible():
            top = widget.mapTo(host, QPoint(0, 0)).y()
            rows.append((top, top + widget.height()))
    return sorted(rows)


def around(host, first, last, margin=24):
    """The part of the window from the widget ``first`` down to the widget
    ``last``, with ``margin`` pixels over and under them, centred."""
    top = first.mapTo(host, QPoint(0, 0)).y() - margin
    height = last.mapTo(host, QPoint(0, last.height())).y() + margin - top
    width = round(height * host.width() / host.height())
    return QRect((host.width() - width) // 2, top, width, height)


def top_of_form(host, side=20, above=20):
    """The top part of the questionnaire that ``host`` shows: the form's full
    width with about ``side`` pixels of the window left and right of it and
    ``above`` pixels over it. It ends between two rows of the form, never in
    the middle of a line of text."""
    form = next(a for a in host.findChildren(QScrollArea) if a.isVisible())
    corner = form.mapTo(host, QPoint(0, 0))
    top = corner.y() - above
    wanted = top + (form.width() + 2 * side) * host.height() / host.width()
    rows = _rows(host, form.widget(), (QLabel, QLineEdit, QRadioButton, QCheckBox))
    gaps = [(upper[1] + lower[0]) // 2 for upper, lower in zip(rows, rows[1:])
            if lower[0] > upper[1]]
    end = min(gaps, key=lambda gap: abs(gap - wanted))
    height = end - top
    width = round(height * host.width() / host.height())
    return QRect(corner.x() + (form.width() - width) // 2, top, width, height)


def answer_questionnaire(host, texts=(), choices=()):
    """Type ``texts`` into the first text fields of the questionnaire that
    ``host`` shows and tick the buttons whose label is in ``choices``."""
    fields = [f for f in host.findChildren(QLineEdit) if f.isVisible()]
    for field, value in zip(fields, texts):
        field.setText(value)
    for button in (host.findChildren(QRadioButton)
                   + host.findChildren(QCheckBox)):
        if button.text() in choices:
            button.setChecked(True)
    pump()


def main():
    ensure_qapplication()
    handler = _Silent()
    host = ExperimentHost()
    pump()

    # --- MUSHRA: three conditions rated, the third one is playing ----------
    cfg = config("drag_and_drop_mushra.yml")
    # the order of the screens is random: take the first one of one attribute
    screen = next(s for s in whispy.mushra_screens(cfg)
                  if s["attribute"] == "tone_color_bright-dark")
    # ... and its place in that order is random too: show it as the fourth
    # screen, so that every run gives the same picture
    progress = dict(screen["progress"])
    progress["current"] = min(4, progress["total"])
    screen = dict(screen, test=[2, 3, 4], progress=progress)
    mushra = DragAndDropMUSHRA(screen=screen, stimuli_handler=handler,
                               drag_and_drop_mushra=cfg, blocking=False,
                               parent=host)
    pump()
    view = mushra.drag_area.view
    width = view._scene.sceneRect().width()
    names = [n for n in view._tiles if n != view._neutral_tile_name]
    low, high = view._values[0], view._values[-1]
    for name, share in zip(names, (0.18, 0.72, 0.41)):
        tile = view._tiles[name]
        view._on_tile_pressed(name, QPointF(0, 0))
        centre = view._value_to_center_x(low + share * (high - low), width)
        tile.setX(centre - tile.boundingRect().width() / 2)
        tile._moved_since_press = True
        view._on_tile_released(name, tile.scenePos())
        pump()
    view._set_active_tile(names[-1], allow_reference_fallback=False)
    save(host, "mushra")
    mushra.unblock()

    # --- staircase N-AFC: every interval heard, the second one chosen ------
    cfg = config("staircase_n_afc.yml")
    staircase = whispy.Staircase.from_config(cfg)
    for correct in (True, True, False, True, True):
        staircase.next_screen()
        staircase.update(correct)
    nafc = NAFC(screen=staircase.next_screen(), stimuli_handler=handler,
                n_afc_config=cfg, blocking=False, parent=host)
    pump()
    for stim_id, button in zip(nafc._choices, nafc._choice_buttons):
        nafc._on_choice_clicked(stim_id, button)
    nafc._on_choice_clicked(nafc._choices[1], nafc._choice_buttons[1])
    save(host, "n-afc")
    nafc.unblock()

    # --- ABX: A, B and X heard, "X is A" chosen ----------------------------
    cfg = config("abx.yml")
    abx = ABX(screen=whispy.abx_screens(cfg)[2], stimuli_handler=handler,
              abx_config=cfg, blocking=False, parent=host)
    pump()
    for label in ("A", "B", "X"):
        abx._on_play_clicked(label)
    abx._clear_playing_highlight()
    abx._on_answer_clicked("A")
    save(host, "abx")
    abx.unblock()

    # --- scale test: stimulus heard, every scale answered ------------------
    cfg = config("scale_testing.yml")
    scale = ScaleTest(screen=whispy.scale_test_screens(cfg)[0],
                      stimuli_handler=handler, scale_test_config=cfg,
                      blocking=False, parent=host)
    pump()
    scale._on_play_clicked()
    shares = iter((0.75, 0.3, 0.5, 0.65))
    for spec in scale._questions:
        share = next(shares, 0.5)
        if spec.qid in scale._sliders:
            slider = scale._sliders[spec.qid]
            span = slider.maximum() - slider.minimum()
            slider.setValue(slider.minimum() + round(share * span))
            scale._on_slider_changed(spec, slider.value())
        else:
            values = [value for value, _ in scale._scale_buttons[spec.qid]]
            scale._on_scale_button_clicked(
                spec, values[round(share * (len(values) - 1))])
    save(host, "scale-test")
    scale.unblock()

    # --- questionnaire: the first answers given ----------------------------
    general = Questionnaire(
        questionnaire=config("questionnaires/questionnaire_general.yml"),
        blocking=False, parent=host)
    pump()
    answer_questionnaire(
        host, texts=("Sennheiser HD 650", "1994", "German"),
        choices=("Prefer not to disclose", "C1 - Advanced Proficient User"))
    save(host, "questionnaire", top_of_form(host))
    general.unblock()

    # --- participant id: the four fields, answered -------------------------
    id_window = ParticipantID(
        participant_id_config=config("participant_id.yml"),
        blocking=False, parent=host)
    pump()
    for field, text in zip(id_window._inputs, ("H", "P", "o", "1")):
        field.setText(text)
        field.clearFocus()          # no text cursor in the picture
    heading = next(label for label in host.findChildren(QLabel)
                   if label.isVisible())
    save(host, "participant-id", around(host, heading, id_window._submit_button))
    id_window.unblock()

    host._allow_close = True
    host.close()


if __name__ == "__main__":
    main()
