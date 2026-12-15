"""Offscreen tests for how InfoWindow sizes and wraps its text.

A welcome, thank-you or block message written as one long YAML paragraph
must wrap inside the window, with nothing cut off at the right, while a
short text keeps its narrow, centered box. A wrapped line has the same
line pitch as a line broken by hand, and on a wide screen a long text wraps
at ``info_max_text_width`` average characters.
"""
import math

import pytest
from PyQt6.QtCore import QRect
from PyQt6.QtGui import QFontMetricsF, QScreen, QTextDocument
from PyQt6.QtWidgets import QLabel

import whispy.ui.info_window as info_window_module
from whispy.ui import ExperimentHost, InfoWindow
from whispy.ui.info_window import _DEFAULT_MAX_TEXT_WIDTH, _SCROLL_WIDTH_MARGIN_FACTOR
from whispy.utils import load_design, read_config

_SENTENCE = (
    "In this experiment you will hear short sounds and rate how natural they "
    "sound to you, on a scale from very unnatural to very natural, and there "
    "are no right or wrong answers, so please answer as you hear it and take "
    "a break when you need one. ")
_LONG_TEXT = "# Welcome!\n\n" + _SENTENCE * 3 + "\n\nClick **Continue**."


@pytest.fixture(params=[False, True], ids=["standalone", "host"])
def make_info(request, pump):
    """Build an InfoWindow standalone or inside an ExperimentHost."""
    windows = []

    def make(text):
        parent = None
        if request.param:
            parent = ExperimentHost()
            pump()
            windows.append(parent)
        info = InfoWindow(text, blocking=False, parent=parent)
        pump()
        windows.append(info)
        return info

    yield make
    for window in windows:
        window.close()
    pump()


def _unwrapped_width(info):
    doc = QTextDocument()
    doc.setDefaultFont(info.info_label.font())
    doc.setMarkdown(info._formatted_text)
    return math.ceil(doc.idealWidth())


def test_long_paragraph_wraps_inside_the_view(make_info):
    info = make_info(_LONG_TEXT)
    label, view = info.info_label, info._scroll_area

    assert _unwrapped_width(info) > view.width()  # the text needs wrapping
    assert label.wordWrap()
    assert label.width() <= view.viewport().width()
    assert view.horizontalScrollBar().maximum() == 0
    # The height is the one of the label's own wrapped layout.
    assert label.height() == label.heightForWidth(label.width())


def test_long_paragraph_leaves_room_for_the_vertical_scroll_bar(make_info):
    info = make_info("\n\n".join([_SENTENCE * 3] * 20))
    label, view = info.info_label, info._scroll_area

    assert view.verticalScrollBar().maximum() > 0
    assert label.width() <= view.viewport().width()
    assert view.horizontalScrollBar().maximum() == 0
    assert label.height() == label.heightForWidth(label.width())


@pytest.mark.parametrize("text", [
    "Hi",
    "# Welcome!\n\nShort line.\n\nClick **Continue**.",
])
def test_short_text_keeps_its_narrow_box(make_info, text):
    info = make_info(text)
    label, view = info.info_label, info._scroll_area

    assert label.width() == _unwrapped_width(info)
    assert view.width() == math.ceil(label.width() * _SCROLL_WIDTH_MARGIN_FACTOR)
    assert info._content_widget.width() == info._minimum_width
    assert label.height() == label.heightForWidth(label.width())
    assert view.verticalScrollBar().maximum() == 0


def _line_tops(label):
    """Return the pixel rows where a rendered line of text starts."""
    image = label.grab().toImage()
    background = image.pixelColor(0, 0).lightness()
    tops, in_line = [], False
    for y in range(image.height()):
        ink = any(abs(image.pixelColor(x, y).lightness() - background) > 60
                  for x in range(0, image.width(), 2))
        if ink and not in_line:
            tops.append(y)
        in_line = ink
    return tops


def _pitches(label):
    tops = _line_tops(label)
    return [b - a for a, b in zip(tops, tops[1:])]


def test_wrapped_and_hand_broken_lines_have_the_same_pitch(make_info):
    # Every line holds a "d", so each line's top is the top of its ascender.
    hand = make_info("\n".join(["word word word"] * 4))
    wrapped = make_info("word " * 200)

    hand_pitches = _pitches(hand.info_label)
    wrapped_pitches = _pitches(wrapped.info_label)
    assert len(hand_pitches) == 3
    assert len(wrapped_pitches) >= 3  # the paragraph wraps into several lines
    assert max(hand_pitches) - min(hand_pitches) <= 1
    assert max(wrapped_pitches) - min(wrapped_pitches) <= 1
    assert abs(wrapped_pitches[0] - hand_pitches[0]) <= 1


@pytest.mark.parametrize("name", ["welcome", "thanks"])
def test_shipped_short_screens_keep_their_layout(make_info, configs, name):
    """The even line pitch does not move a line of the shipped screens."""
    text = read_config(configs / f"{name}.yml")["ui"]["message"]
    info = make_info(text)
    label = info.info_label

    plain = QLabel()
    plain.setFont(label.font())
    plain.setTextFormat(info_window_module.Qt.TextFormat.MarkdownText)
    plain.setText(info._formatted_text)
    plain.setWordWrap(True)
    plain.setStyleSheet(label.styleSheet())
    plain.setFixedSize(label.size())

    assert label.height() == plain.heightForWidth(label.width())
    assert _line_tops(label) == _line_tops(plain)


@pytest.fixture
def wide_screen(monkeypatch):
    """Simulate a wide screen like the 3600 x 2260 px one (1800 x 1130 pt)."""
    monkeypatch.setattr(
        QScreen, "availableGeometry", lambda self: QRect(0, 0, 1800, 1130))


def _with_design(monkeypatch, **keys):
    design = load_design()
    design.update(keys)
    monkeypatch.setattr(info_window_module, "load_design", lambda: dict(design))


def _limit(info, chars):
    average = QFontMetricsF(info.info_label.font()).averageCharWidth()
    return math.ceil(chars * average)


def test_long_text_wraps_at_the_max_text_width_on_a_wide_screen(make_info, wide_screen):
    info = make_info(_LONG_TEXT)
    label, view = info.info_label, info._scroll_area

    assert load_design()["info_max_text_width"] == _DEFAULT_MAX_TEXT_WIDTH
    assert _unwrapped_width(info) > _limit(info, _DEFAULT_MAX_TEXT_WIDTH)
    assert label.width() <= _limit(info, _DEFAULT_MAX_TEXT_WIDTH)
    assert label.width() > _limit(info, _DEFAULT_MAX_TEXT_WIDTH) * 0.8
    assert label.height() == label.heightForWidth(label.width())
    assert view.horizontalScrollBar().maximum() == 0


def test_max_text_width_null_uses_the_screen_width(make_info, wide_screen, monkeypatch):
    _with_design(monkeypatch, info_max_text_width=None)
    info = make_info(_LONG_TEXT)

    assert info.info_label.width() > _limit(info, _DEFAULT_MAX_TEXT_WIDTH) * 1.5


def test_max_text_width_follows_the_config(make_info, wide_screen, monkeypatch):
    _with_design(monkeypatch, info_max_text_width=40)
    info = make_info(_LONG_TEXT)

    assert info.info_label.width() <= _limit(info, 40)
    assert info.info_label.width() > _limit(info, 40) * 0.8


@pytest.mark.parametrize("bad", ["wide", -5, 0, True, [90], float("nan")])
def test_bad_max_text_width_falls_back_to_the_default(make_info, wide_screen, monkeypatch, bad):
    _with_design(monkeypatch, info_max_text_width=bad)
    info = make_info(_LONG_TEXT)

    assert info._max_text_width == _DEFAULT_MAX_TEXT_WIDTH
    assert info.info_label.width() <= _limit(info, _DEFAULT_MAX_TEXT_WIDTH)
    assert info.info_label.width() > _limit(info, _DEFAULT_MAX_TEXT_WIDTH) * 0.8


def test_short_text_keeps_its_narrow_box_on_a_wide_screen(make_info, wide_screen):
    info = make_info("# Welcome!\n\nShort line.\n\nClick **Continue**.")

    assert info.info_label.width() == _unwrapped_width(info)
    assert info._content_widget.width() == info._minimum_width
