"""Bad size values in a ``ui:`` block fall back instead of raising.

The shared layout keys (``window_size``, ``content_area_size``) and a
screen's ``progress`` are only used when a test screen is built, in a full
experiment after welcome and consent with a participant seated. A value Qt
cannot take must therefore resolve to a usable size, and every valid value
must resolve exactly as before.
"""
import pytest
from PyQt6.QtWidgets import QApplication, QProgressBar

import whispy
from whispy.ui import NAFC, ExperimentHost
from whispy.ui.base import _BaseUIWindow, build_progress_widget
from whispy.utils import read_config


def _desktop_size():
    geometry = QApplication.primaryScreen().virtualGeometry()
    return geometry.width(), geometry.height()


@pytest.fixture
def window(pump):
    """A plain hidden window to call the size resolver on."""
    host = ExperimentHost(design={"window_size": [640, 480]}, debug=True)
    pump()
    yield host
    host.close()
    pump()


# --- content_area_size ---------------------------------------------------

@pytest.mark.parametrize("area", [{"x": 75, "y": 80}, "wide", 75, None, [75]])
def test_area_size_that_is_no_pair_fills_the_window(area):
    size = _BaseUIWindow._resolve_area_size(
        (1000, 800), area, min_size=(100, 100), reserved=(40, 60))
    assert size == (960, 740)


@pytest.mark.parametrize("area, expected", [
    ([75, 80], (750, 640)),
    ([60.5, "50"], (605, 400)),
    ([0, 0], (100, 100)),
    ([150, -3], (960, 100)),
])
def test_valid_area_size_is_unchanged(area, expected):
    assert _BaseUIWindow._resolve_area_size(
        (1000, 800), area, min_size=(100, 100), reserved=(40, 60)) == expected


# --- window_size ---------------------------------------------------------

@pytest.mark.parametrize("size", [
    [float("inf"), 600], [600, float("-inf")], [float("nan"), 600],
    ["big", 600], "big", None, [800]])
def test_window_size_that_is_no_number_pair_falls_back(window, size):
    assert window._resolve_window_size(size, fallback=(1000, 700)) == (1000, 700, False)


def test_window_size_beyond_the_desktop_is_clamped_to_it(window):
    desk_w, desk_h = _desktop_size()
    assert window._resolve_window_size(
        [1e12, 600], fallback=(1000, 700)) == (desk_w, min(600, desk_h), False)
    assert window._resolve_window_size(
        [500, 10**20], fallback=(1000, 700)) == (min(500, desk_w), desk_h, False)


@pytest.mark.parametrize("size, expected", [
    ([640, 480], (640, 480)), ([300.9, "200"], (300, 200)), ([-5, -5], (-5, -5))])
def test_valid_window_size_is_unchanged(window, size, expected):
    assert window._resolve_window_size(size, fallback=(1000, 700)) == (*expected, False)


def test_window_size_keeps_the_minimum(window):
    assert window._resolve_window_size(
        [10, 10], fallback=(1000, 700), minimum_size=(400, 300)) == (400, 300, False)


@pytest.mark.parametrize("size, expected", [
    ([float("inf"), 600], (1000, 700)),  # ExperimentHost's fallback
    ([1e12, 600], ("desktop", 600))])
def test_host_with_huge_window_size_opens(pump, size, expected):
    host = ExperimentHost(design={"window_size": size}, debug=True)
    pump()
    if expected[0] == "desktop":
        expected = (_desktop_size()[0], expected[1])
    assert (host.width(), host.height()) == expected
    host.close()
    pump()


# --- through a real test screen -----------------------------------------

@pytest.mark.parametrize("key, value", [
    ("content_area_size", {"x": 75, "y": 80}),
    ("window_size", [float("inf"), 600]),
    ("window_size", [1e12, 600]),
])
def test_nafc_screen_builds_with_a_bad_size(configs, stub_handler_cls, pump, key, value):
    base = read_config(str(configs / "staircase_n_afc.yml"))
    cfg = dict(base, ui=dict(base["ui"], **{key: value}))
    handler = stub_handler_cls(list(cfg["SoundDevice"]))
    host = ExperimentHost(design=cfg.get("ui"), debug=True)
    pump()
    trial = NAFC(screen=whispy.Staircase.from_config(cfg).next_screen(),
                 stimuli_handler=handler, n_afc_config=cfg,
                 blocking=False, parent=host)
    pump()
    # the screen fits the host: nothing forces it to grow
    assert host.centralWidget().minimumSizeHint().width() <= host.width()
    trial.unblock()
    host.close()
    pump()


# --- progress ------------------------------------------------------------

def test_progress_beyond_the_qt_range_shows_the_fraction():
    widget = build_progress_widget({"current": 2**30, "total": 2**31})
    assert widget is not None
    bar = widget.findChild(QProgressBar)
    assert (bar.minimum(), bar.maximum(), bar.value()) == (0, 1000, 500)


def test_valid_progress_is_unchanged():
    widget = build_progress_widget({"current": 3, "total": 20})
    bar = widget.findChild(QProgressBar)
    assert (bar.minimum(), bar.maximum(), bar.value()) == (0, 20, 3)
