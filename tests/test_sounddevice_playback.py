"""Tests for SoundDevice.play and SoundDevice.stop.

No sound device is needed: ``sounddevice.play`` and ``sounddevice.stop`` are
replaced by recorders, and the WAVs are written to ``tmp_path``. The stimuli
are stereo with 441 samples, so an array passed with channels and
samples swapped has a different shape. The sampling rate is not checked here.
"""
import inspect

import numpy as np
import pyfar as pf
import pytest
import sounddevice

from whispy.interfaces import SoundDevice

N_SAMPLES = 441


@pytest.fixture
def calls(monkeypatch):
    """Record every ``sounddevice.play`` and ``sounddevice.stop`` call."""
    recorded = []
    signature = inspect.signature(sounddevice.play)

    def play(*args, **kwargs):
        bound = signature.bind(*args, **kwargs)
        bound.apply_defaults()
        recorded.append(("play", bound.arguments["data"], bound.arguments))

    def stop(*args, **kwargs):
        recorded.append(("stop", None, None))

    monkeypatch.setattr(sounddevice, "play", play)
    monkeypatch.setattr(sounddevice, "stop", stop)
    return recorded


@pytest.fixture
def stimuli(tmp_path):
    """Two stereo WAVs: ``a`` (1 kHz left, 500 Hz right) and ``b``."""
    time = np.arange(N_SAMPLES) / 44100
    for name, scale in (("a", 0.5), ("b", 0.25)):
        data = scale * np.stack([np.sin(2 * np.pi * 1000 * time),
                                 np.sin(2 * np.pi * 500 * time)])
        pf.io.write_audio(pf.Signal(data, 44100), tmp_path / f"{name}.wav")
    return {"SoundDevice": {"a": {"file": "a.wav"}, "b": {"file": "b.wav"}}}


def names(calls):
    return [name for name, *_ in calls]


@pytest.mark.parametrize("loop", [True, False])
def test_play_passes_samples_by_channels_and_the_loop_flag(
        stimuli, tmp_path, calls, loop):
    handler = SoundDevice(stimuli, tmp_path, loop=loop)
    calls.clear()

    handler.play("a")

    plays = [call for call in calls if call[0] == "play"]
    assert len(plays) == 1
    _, data, arguments = plays[0]
    assert data.shape == (N_SAMPLES, 2)
    np.testing.assert_array_equal(data, handler.stimuli["a"]["signal"].time.T)
    assert arguments["loop"] is loop
    assert arguments["blocking"] is False  # the window must stay responsive


def test_play_plays_the_requested_stimulus(stimuli, tmp_path, calls):
    handler = SoundDevice(stimuli, tmp_path, loop=False)
    calls.clear()

    handler.play("b")

    data = [call[1] for call in calls if call[0] == "play"][0]
    np.testing.assert_array_equal(data, handler.stimuli["b"]["signal"].time.T)
    assert not np.array_equal(data, handler.stimuli["a"]["signal"].time.T)


def test_play_stops_the_running_playback_first(stimuli, tmp_path, calls):
    handler = SoundDevice(stimuli, tmp_path, loop=True)
    calls.clear()

    handler.play("a")
    handler.play("b")

    assert names(calls) == ["stop", "play", "stop", "play"]


@pytest.mark.parametrize("stimulus", [None, "a"])
def test_stop_stops_the_sound_device(stimuli, tmp_path, calls, stimulus):
    handler = SoundDevice(stimuli, tmp_path, loop=True)
    calls.clear()

    handler.stop(stimulus)

    assert names(calls) == ["stop"]
