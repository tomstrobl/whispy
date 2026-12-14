"""Every test UI needs a stimuli handler and says so before it opens a window.

A UI cannot build a handler itself (the handler needs the experiment config
and the stimuli folder), so ``stimuli_handler`` is a required argument and an
explicit ``None`` raises an error that names the UI and the function that
builds a handler.
"""
import pytest
from PyQt6.QtWidgets import QApplication

from whispy.ui import ABX, NAFC, DragAndDropMUSHRA, ScaleTest
from whispy.ui.base import ensure_qapplication, require_stimuli_handler

UIS = [NAFC, ABX, ScaleTest, DragAndDropMUSHRA]


@pytest.mark.parametrize("ui", UIS, ids=lambda ui: ui.__name__)
def test_none_handler_raises_a_message_that_names_the_ui_and_the_fix(ui):
    ensure_qapplication()
    windows_before = set(QApplication.topLevelWidgets())

    with pytest.raises(TypeError) as error:
        ui(stimuli_handler=None, blocking=False)

    message = str(error.value)
    assert message.startswith(f"{ui.__name__} needs a stimuli handler")
    assert "build_stimuli_handler(config, stimuli_dir)" in message
    assert f"{ui.__name__}(stimuli_handler=...)" in message
    # the check runs before the window is built
    assert set(QApplication.topLevelWidgets()) == windows_before


@pytest.mark.parametrize("ui", UIS, ids=lambda ui: ui.__name__)
def test_handler_is_a_required_argument(ui):
    with pytest.raises(TypeError, match="stimuli_handler"):
        ui(blocking=False)


def test_a_handler_is_returned_unchanged():
    handler = object()
    assert require_stimuli_handler(handler, "NAFC") is handler
