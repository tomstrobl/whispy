"""Offscreen tests of the window shell that every UI shares.

``_BaseUIWindow`` (``whispy/ui/base.py``) holds the guards that keep a
participant inside the experiment: a window without ``debug`` ignores a close
request, the ``ExperimentHost`` has no close button, ``wait_until_closed()``
blocks until the trial calls ``unblock()``, and closing the host releases a
trial that is still waiting. ``InfoWindow`` popups shown with
``blocking=False`` are kept alive in ``_orphaned_windows`` until Continue
closes them.

The tests run the real blocking loops. Each wait has a safety timer that
quits the loop after a time limit and is recorded, so a broken loop fails
the test instead of hanging the suite.
"""
import pytest
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QMainWindow

from whispy.ui import ExperimentHost, InfoWindow
from whispy.ui import info_window as info_window_module

SAFETY_MS = 2000


@pytest.fixture
def make_host(pump):
    """Build ``ExperimentHost`` windows and close them all after the test."""
    hosts = []

    def _make(**kwargs):
        host = ExperimentHost(**kwargs)
        pump()
        hosts.append(host)
        return host

    yield _make
    for host in hosts:
        if host.isVisible():
            host.close()
    pump()


def _wait_with_limit(window, events, action, delay_ms=50):
    """Run ``window.wait_until_closed()`` with ``action`` on a timer.

    ``events`` gets ``"before"``, then ``"action"`` when the timer fires, then
    ``"after"`` when the wait returns. If the wait still runs after
    ``SAFETY_MS``, ``"safety"`` is recorded and the loop is quit by force.
    """
    def _act():
        events.append("action")
        action()

    def _safety():
        events.append("safety")
        loop = window._wait_loop
        if loop is not None and loop.isRunning():
            loop.quit()

    safety = QTimer()
    safety.setSingleShot(True)
    safety.timeout.connect(_safety)
    safety.start(SAFETY_MS)
    QTimer.singleShot(delay_ms, _act)

    events.append("before")
    window.wait_until_closed()
    events.append("after")
    safety.stop()


# --- close guard ------------------------------------------------------------

def test_window_without_debug_ignores_a_close_request(make_host, pump):
    host = make_host()
    assert host.isVisible()

    # What the OS close button or Cmd+W does: a plain QWidget close request,
    # not the explicit ``close()`` that the caller uses.
    QMainWindow.close(host)
    pump()

    assert host.isVisible()


def test_window_with_debug_closes_on_a_close_request(make_host, pump):
    host = make_host(debug=True)
    assert host.isVisible()

    QMainWindow.close(host)
    pump()

    assert not host.isVisible()


def test_explicit_close_closes_a_window_without_debug(make_host, pump):
    host = make_host()

    host.close()
    pump()

    assert not host.isVisible()


def test_host_close_button_is_disabled_without_debug(make_host):
    host = make_host()

    assert not host.windowFlags() & Qt.WindowType.WindowCloseButtonHint


def test_host_close_button_is_enabled_with_debug(make_host):
    host = make_host(debug=True)

    assert host.windowFlags() & Qt.WindowType.WindowCloseButtonHint


# --- blocking loop ----------------------------------------------------------

def test_wait_until_closed_blocks_until_unblock(make_host):
    host = make_host()
    info = InfoWindow("Please wait.", parent=host, blocking=False)
    events = []

    _wait_with_limit(info, events, info.unblock)

    assert events == ["before", "action", "after"]
    assert host.isVisible()


def test_closing_the_host_releases_a_waiting_trial(make_host):
    host = make_host()
    info = InfoWindow("Please wait.", parent=host, blocking=False)
    events = []

    # The trial's own loop is the host's active child loop; only the host's
    # closeEvent can quit it here, since nobody calls ``info.unblock()``.
    _wait_with_limit(info, events, host.close)

    assert events == ["before", "action", "after"]
    assert not host.isVisible()


# --- InfoWindow popup life cycle --------------------------------------------

def test_non_blocking_popup_is_kept_alive_until_continue(pump):
    popup = InfoWindow("Read this.", blocking=False)
    pump()
    try:
        assert popup.isVisible()
        assert popup in info_window_module._orphaned_windows

        popup.continue_button.click()
        pump()

        assert not popup.isVisible()
        assert popup not in info_window_module._orphaned_windows
    finally:
        if popup.isVisible():
            popup.close()
            pump()


def test_popup_without_debug_ignores_a_close_request(pump):
    popup = InfoWindow("Read this.", blocking=False)
    pump()
    try:
        QMainWindow.close(popup)
        pump()

        assert popup.isVisible()
    finally:
        popup.close()
        pump()
