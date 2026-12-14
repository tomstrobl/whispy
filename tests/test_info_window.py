"""Offscreen tests for how InfoWindow sizes and wraps its text.

A welcome, thank-you or block message written as one long YAML paragraph
must wrap inside the window, with nothing cut off at the right, while a
short text keeps its narrow, centered box.
"""
import math

import pytest
from PyQt6.QtGui import QTextDocument

from whispy.ui import ExperimentHost, InfoWindow
from whispy.ui.info_window import _SCROLL_WIDTH_MARGIN_FACTOR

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
