"""Tests for build_stimuli_handler and OSCHandler.

No sound device and no network are needed: the WAVs are written to
``tmp_path`` (``SoundDevice`` only loads them at construction) and the OSC
client is replaced by one that records what it would send.
"""
import numpy as np
import pyfar as pf
import pytest
import sounddevice as sd
import yaml

from whispy.interfaces import OSCHandler, SoundDevice, build_stimuli_handler
from whispy.utils import read_config


class RecordingClient:
    """Stands in for ``SimpleUDPClient``: records, sends nothing."""

    instances = []

    def __init__(self, ip, port):
        self.ip, self.port = ip, port
        self.sent = []
        RecordingClient.instances.append(self)

    def send_message(self, address, args):
        self.sent.append((address, args))


@pytest.fixture(autouse=True)
def osc_client(monkeypatch):
    """Replace the UDP client for every test of this module."""
    RecordingClient.instances = []
    monkeypatch.setattr(
        "whispy.interfaces.stimuli_handlers.SimpleUDPClient", RecordingClient)
    return RecordingClient


@pytest.fixture
def config(tmp_path):
    """A config with both backends for the stimuli ``a`` and ``b``."""
    for name in ("a.wav", "b.wav"):
        time = np.arange(441) / 44100
        signal = pf.Signal(0.5 * np.sin(2 * np.pi * 1000 * time), 44100)
        pf.io.write_audio(signal, tmp_path / name)
    return {
        "SoundDevice": {"a": {"file": "a.wav"}, "b": {"file": "b.wav"}},
        "OSCHandler": {
            "ip": "10.0.0.7",
            "port": 7000,
            "stop_address": "/stop",
            "stop_args": [0],
            "stimuli": {
                "a": {"address": "/play", "args": [1, "left"]},
                "b": {"address": "/play/b"},
            },
        },
    }


def sent(handler):
    return handler._client.sent


# --------------------------------------------------- build_stimuli_handler
@pytest.mark.parametrize("output", [None, "sounddevice", " SoundDevice "])
def test_output_sounddevice_builds_a_sounddevice(config, tmp_path, output,
                                                 osc_client):
    if output is not None:
        config["output"] = output
    handler = build_stimuli_handler(config, tmp_path, loop=False)

    assert type(handler) is SoundDevice
    assert set(handler.stimuli) == {"a", "b"}
    assert handler.sampling_rate == 44100
    assert osc_client.instances == []  # no OSC client was opened


@pytest.mark.parametrize("loop", [True, False])
def test_loop_reaches_the_sounddevice(config, tmp_path, loop):
    assert build_stimuli_handler(config, tmp_path, loop=loop).loop is loop


def test_each_sounddevice_plays_at_its_own_sampling_rate(tmp_path,
                                                        monkeypatch):
    # Two tests with different sampling rates in one kernel: building the
    # second handler must not change the playback speed of the first.
    for name, rate in (("x.wav", 44100), ("y.wav", 48000)):
        signal = pf.Signal(0.1 * np.ones((1, rate)), rate)
        pf.io.write_audio(signal, tmp_path / name)
    played = []
    monkeypatch.setattr(
        "sounddevice.play",
        lambda data, samplerate=None, **kwargs: played.append(
            (data.shape, samplerate, kwargs)))
    monkeypatch.setattr("sounddevice.stop", lambda *args, **kwargs: None)
    monkeypatch.setattr("sounddevice.default.samplerate", None)

    first = SoundDevice({"SoundDevice": {"x": {"file": "x.wav"}}}, tmp_path,
                        loop=False)
    second = SoundDevice({"SoundDevice": {"y": {"file": "y.wav"}}}, tmp_path,
                         loop=True)
    first.play("x")
    second.play("y")
    first.play("x")

    assert played == [((44100, 1), 44100, {"loop": False}),
                      ((48000, 1), 48000, {"loop": True}),
                      ((44100, 1), 44100, {"loop": False})]
    # the process-wide default stays untouched
    assert sd.default.samplerate is None


def test_loop_is_on_by_default(config, tmp_path):
    assert build_stimuli_handler(config, tmp_path).loop is True


@pytest.mark.parametrize("output", ["osc", "OSC", " Osc "])
def test_output_osc_builds_an_osc_handler_without_wavs(config, output):
    config["output"] = output
    del config["SoundDevice"]  # the OSC backend needs no files and no folder
    handler = build_stimuli_handler(config)

    assert type(handler) is OSCHandler
    assert (handler._client.ip, handler._client.port) == ("10.0.0.7", 7000)
    assert set(handler.stimuli) == {"a", "b"}


def test_ip_and_port_arguments_win_over_the_config(config):
    config["output"] = "osc"
    handler = build_stimuli_handler(config, ip="192.168.0.2", port=5005)
    assert (handler._client.ip, handler._client.port) == ("192.168.0.2", 5005)


def test_the_config_can_be_a_path(config, tmp_path):
    path = tmp_path / "config.yml"
    path.write_text(yaml.safe_dump({**config, "output": "osc"}),
                    encoding="utf-8")
    assert type(build_stimuli_handler(str(path))) is OSCHandler

    path.write_text(yaml.safe_dump({**config, "output": "sounddevice"}),
                    encoding="utf-8")
    assert type(build_stimuli_handler(str(path), tmp_path)) is SoundDevice


def test_an_unknown_output_fails_at_load_time_and_names_the_value(config):
    config["output"] = "jack"
    with pytest.raises(ValueError, match="'jack'.*'sounddevice' or 'osc'"):
        build_stimuli_handler(config)


def test_a_missing_block_for_the_chosen_output_fails_at_load_time(
        config, tmp_path):
    osc_only = {"output": "sounddevice", "OSCHandler": config["OSCHandler"]}
    with pytest.raises(ValueError, match="SoundDevice"):
        build_stimuli_handler(osc_only, tmp_path)

    wav_only = {"output": "osc", "SoundDevice": config["SoundDevice"]}
    with pytest.raises(ValueError, match="OSCHandler"):
        build_stimuli_handler(wav_only, tmp_path)


def test_a_sounddevice_without_a_folder_fails_at_load_time(config):
    with pytest.raises(ValueError, match="base_dir"):
        build_stimuli_handler(config)


@pytest.mark.parametrize("name", [
    "abx.yml", "drag_and_drop_mushra.yml", "scale_testing.yml",
    "staircase_n_afc.yml"])
def test_every_shipped_config_works_with_both_outputs(configs, name):
    cfg = read_config(str(configs / name))
    assert cfg["output"] == "sounddevice"

    handler = build_stimuli_handler({**cfg, "output": "osc"})
    # switching the output key must not lose a stimulus
    assert set(handler.stimuli) == set(cfg["SoundDevice"])
    for stimulus in cfg["SoundDevice"]:
        handler.play(stimulus)
    addresses = [address for address, _ in sent(handler)]
    assert len(set(addresses)) == len(cfg["SoundDevice"])
    assert all(address.startswith("/") for address in addresses)


# -------------------------------------------------------------- OSCHandler
def test_play_sends_the_address_and_args_of_the_stimulus(config):
    handler = OSCHandler(config)
    handler.play("a")
    handler.play("b")
    assert sent(handler) == [("/play", [1, "left"]), ("/play/b", [])]


def test_stop_sends_the_stop_address_with_its_args(config):
    handler = OSCHandler(config)
    handler.stop()
    handler.stop("a")  # the stimulus is ignored: one stop for everything
    assert sent(handler) == [("/stop", [0]), ("/stop", [0])]


def test_stop_args_default_to_none(config):
    del config["OSCHandler"]["stop_args"]
    handler = OSCHandler(config)
    handler.stop()
    assert sent(handler) == [("/stop", [])]


def test_stop_without_a_stop_address_sends_nothing(config):
    del config["OSCHandler"]["stop_address"]
    handler = OSCHandler(config)
    handler.stop()
    handler.stop("a")
    assert sent(handler) == []

    handler.play("a")  # and playing still works
    assert sent(handler) == [("/play", [1, "left"])]


def test_ip_and_port_default_to_localhost_9000():
    handler = OSCHandler({"OSCHandler": {"stimuli": {}}})
    assert (handler._client.ip, handler._client.port) == ("127.0.0.1", 9000)


def test_ip_and_port_come_from_the_config_unless_given(config):
    handler = OSCHandler(config)
    assert (handler._client.ip, handler._client.port) == ("10.0.0.7", 7000)
    handler = OSCHandler(config, ip="localhost", port="8001")
    assert (handler._client.ip, handler._client.port) == ("localhost", 8001)


def test_a_missing_config_or_block_fails_at_load_time(config):
    with pytest.raises(ValueError, match="needs a stimuli config"):
        OSCHandler()
    with pytest.raises(ValueError, match="OSCHandler"):
        OSCHandler({"SoundDevice": config["SoundDevice"]})


@pytest.mark.parametrize("entry", [{}, {"args": [1]}, "/play", None])
def test_a_stimulus_without_an_address_fails_at_load_time(config, entry):
    config["OSCHandler"]["stimuli"]["broken"] = entry
    with pytest.raises(ValueError, match="'broken'.*address"):
        OSCHandler(config)


@pytest.mark.parametrize("args, expected", [
    (1, [1]),
    (2.5, [2.5]),
    ("left", ["left"]),  # one text is one argument, never its characters
    (True, [True]),
    (None, []),
])
def test_one_value_for_args_is_sent_as_one_argument(config, args, expected):
    config["OSCHandler"]["stimuli"]["a"]["args"] = args
    handler = OSCHandler(config)
    handler.play("a")
    assert sent(handler) == [("/play", expected)]


@pytest.mark.parametrize("stop_args, expected", [(0, [0]), ("off", ["off"])])
def test_one_value_for_stop_args_is_sent_as_one_argument(config, stop_args,
                                                         expected):
    config["OSCHandler"]["stop_args"] = stop_args
    handler = OSCHandler(config)
    handler.stop()
    assert sent(handler) == [("/stop", expected)]


@pytest.mark.parametrize("address", [1, None, "", "play"])
def test_an_address_that_is_not_an_osc_path_fails_at_load_time(config,
                                                               address):
    config["OSCHandler"]["stimuli"]["a"]["address"] = address
    with pytest.raises(ValueError, match="'a': address must .* start"):
        OSCHandler(config)


def test_args_osc_cannot_send_fail_at_load_time(config):
    config["OSCHandler"]["stimuli"]["a"]["args"] = {"channel": 1}
    with pytest.raises(ValueError, match="'a': args must be a list"):
        OSCHandler(config)


def test_a_bad_stop_address_fails_at_load_time(config):
    config["OSCHandler"]["stop_address"] = "stop"
    with pytest.raises(ValueError, match="stop_address must"):
        OSCHandler(config)


def test_one_error_lists_every_problem_of_the_block(config):
    config["OSCHandler"]["stop_args"] = {"x": 1}
    config["OSCHandler"]["stimuli"]["a"]["address"] = 1
    config["OSCHandler"]["stimuli"]["b"]["args"] = [{"x": 1}]
    with pytest.raises(ValueError) as error:
        OSCHandler(config)
    message = str(error.value)
    assert "stop_args" in message
    assert "'a': address" in message
    assert "'b': args" in message


@pytest.mark.parametrize("block", [None, "osc", {"stimuli": None},
                                   {"stimuli": ["/play"]}])
def test_a_malformed_block_fails_with_a_value_error(block):
    with pytest.raises(ValueError, match="OSCHandler"):
        OSCHandler({"OSCHandler": block})
