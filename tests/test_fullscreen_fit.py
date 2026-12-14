"""The N-AFC, ABX and scale-testing screens fit the fullscreen window.

The content area sits below a top offset (``content_top_share`` of the free
height) and extends downward a little for the progress bar. Offset, area and
extension together must never be taller than the window: a taller content
cuts the progress bar at the bottom edge of a standalone window and makes a
shared ``ExperimentHost`` grow and leave fullscreen.
"""
import pytest

import whispy
from whispy.ui import ABX, NAFC, ExperimentHost, ScaleTest
from whispy.ui.base import _BaseUIWindow
from whispy.utils import read_config

# simulated monitors (px): Full HD, two laptop sizes, Qt's offscreen default
MONITORS = [(1920, 1080), (1366, 768), (1280, 720), (800, 800)]


def _nafc(cfg, handler, host):
    return NAFC(screen=whispy.Staircase.from_config(cfg).next_screen(),
                stimuli_handler=handler, n_afc_config=cfg,
                blocking=False, parent=host)


def _abx(cfg, handler, host):
    return ABX(screen=whispy.abx_screens(cfg)[0], stimuli_handler=handler,
               abx_config=cfg, blocking=False, parent=host)


def _scale_test(cfg, handler, host):
    return ScaleTest(screen=whispy.scale_test_screens(cfg)[0],
                     stimuli_handler=handler, scale_test_config=cfg,
                     blocking=False, parent=host)


UIS = {
    "NAFC": (_nafc, "staircase_n_afc.yml"),
    "ABX": (_abx, "abx.yml"),
    "ScaleTest": (_scale_test, "scale_testing.yml"),
}


@pytest.fixture
def show_trial(pump, configs, stub_handler_cls):
    """Show the first trial of a shipped config inside an ExperimentHost."""
    hosts = []

    def _show(name):
        build, config_name = UIS[name]
        cfg = read_config(str(configs / config_name))
        host = ExperimentHost(design=cfg.get("ui"))
        hosts.append(host)
        pump()
        build(cfg, stub_handler_cls(list(cfg["SoundDevice"])), host)
        for _ in range(5):
            pump()
        return host

    yield _show
    for host in hosts:
        host.close()
    pump()


@pytest.mark.parametrize("window_height", [600, 720, 768, 800, 1080, 1440])
@pytest.mark.parametrize("area_percent", [50, 75, 80, 90, 100])
@pytest.mark.parametrize("top_share", [0.0, 0.5, 0.6, 0.9, 1.0])
def test_offset_area_and_drop_never_exceed_the_window(
        window_height, area_percent, top_share):
    _, area_height = _BaseUIWindow._resolve_area_size(
        (1000, window_height), [75, area_percent],
        min_size=(300, 200), reserved=(28, 28))
    free = window_height - 28 - area_height

    top_offset, drop = _BaseUIWindow._resolve_vertical_offsets(
        window_height, area_height, top_share, reserved=28)

    assert top_offset == round(top_share * free)
    assert 0 <= drop <= 24
    assert 28 + top_offset + area_height + drop <= window_height
    # the progress bar drops as far as the free height below allows
    assert drop == min(24, free - top_offset)


def test_drop_is_the_full_24_px_when_there_is_room():
    assert _BaseUIWindow._resolve_vertical_offsets(
        1440, 1152, 0.6, reserved=28) == (156, 24)


def test_drop_shrinks_to_what_the_top_offset_leaves():
    # 1080 px window, 80 % area, content_top_share 0.9 (staircase_n_afc.yml):
    # 188 px are free, 169 go above, so only 19 are left below.
    assert _BaseUIWindow._resolve_vertical_offsets(
        1080, 864, 0.9, reserved=28) == (169, 19)


@pytest.mark.parametrize("name", list(UIS))
@pytest.mark.parametrize("monitor", MONITORS, ids=lambda m: f"{m[0]}x{m[1]}")
def test_content_is_not_taller_than_a_fullscreen_window(
        name, monitor, show_trial, monkeypatch):
    monkeypatch.setattr(
        _BaseUIWindow, "_target_screen_size", lambda self: monitor)

    host = show_trial(name)

    assert host.centralWidget().minimumSizeHint().height() <= monitor[1]


@pytest.mark.parametrize("name", list(UIS))
def test_shared_host_stays_fullscreen_with_a_trial(name, show_trial):
    host = show_trial(name)
    screen_height = host.screen().geometry().height()

    assert host.isFullScreen()
    assert host.height() == screen_height
