"""Tests for the stimulus pre-flight check and the rules SoundDevice shares.

No sound device is needed: the WAVs are written to ``tmp_path`` and
``SoundDevice`` only loads them at construction.
"""
import copy

import numpy as np
import pyfar as pf
import pytest
import soundfile as sf

from whispy.interfaces import SoundDevice
from whispy.utils import check_stimuli, read_config
from whispy.utils.stimuli_checks import (
    _empty_stimulus_ids, _load_audio_stimuli, _used_stimulus_ids)

REPO_EXAMPLES = "examples/demo_stimuli"


def write_wav(folder, name, peak=0.5, sampling_rate=44100):
    """Write a short sine whose largest sample is exactly ``peak``.

    A float WAV, so a peak of 1 or more survives the round trip (a 16-bit
    file would limit it to just below 1).
    """
    time = np.arange(441) / sampling_rate
    sine = np.sin(2 * np.pi * 1000 * time)
    signal = pf.Signal(peak * sine / np.max(np.abs(sine)), sampling_rate)
    pf.io.write_audio(signal, folder / name, subtype="DOUBLE")


@pytest.fixture
def good_set(tmp_path):
    """Two fine WAVs and an ABX-shaped config that uses both."""
    write_wav(tmp_path, "a.wav")
    write_wav(tmp_path, "b.wav")
    cfg = {
        "SoundDevice": {"a": {"file": "a.wav"}, "b": {"file": "b.wav"}},
        "pairs": [{"a": "a", "b": "b", "name": "pair one"}],
    }
    return cfg, tmp_path


# ------------------------------------------------------- _load_audio_stimuli
def test_good_set_has_no_problems(good_set):
    cfg, folder = good_set
    entries, problems = _load_audio_stimuli(cfg["SoundDevice"], folder)
    assert problems == []
    assert [e.stimulus_id for e in entries] == ["a", "b"]
    assert all(e.signal is not None for e in entries)
    assert entries[0].sampling_rate == 44100
    assert entries[0].peak == pytest.approx(0.5, abs=0.01)


def test_clipping_file_is_a_problem(good_set):
    cfg, folder = good_set
    write_wav(folder, "a.wav", peak=1.0)
    entries, problems = _load_audio_stimuli(cfg["SoundDevice"], folder)
    assert entries[0].clips and not entries[1].clips
    assert len(problems) == 1 and "'a'" in problems[0]
    assert "clips" in problems[0]


def test_peak_just_below_full_scale_is_fine(good_set):
    cfg, folder = good_set
    write_wav(folder, "a.wav", peak=0.99)
    _, problems = _load_audio_stimuli(cfg["SoundDevice"], folder)
    assert problems == []


def test_mixed_sampling_rates_are_a_problem(good_set):
    cfg, folder = good_set
    write_wav(folder, "b.wav", sampling_rate=48000)
    _, problems = _load_audio_stimuli(cfg["SoundDevice"], folder)
    assert len(problems) == 1
    assert "44100 Hz" in problems[0] and "48000 Hz" in problems[0]


def test_missing_file_is_a_problem(good_set):
    cfg, folder = good_set
    (folder / "b.wav").unlink()
    entries, problems = _load_audio_stimuli(cfg["SoundDevice"], folder)
    assert entries[1].missing and entries[1].signal is None
    assert len(problems) == 1 and "file not found" in problems[0]


def test_unreadable_file_is_a_problem(good_set):
    cfg, folder = good_set
    (folder / "b.wav").write_text("this is not audio")
    _, problems = _load_audio_stimuli(cfg["SoundDevice"], folder)
    assert len(problems) == 1 and "could not read" in problems[0]


def write_empty_wav(folder, name, sampling_rate=44100):
    """Write a valid WAV header with zero frames."""
    sf.write(folder / name, np.zeros(0), sampling_rate)


def test_file_without_samples_is_a_problem(good_set):
    cfg, folder = good_set
    write_empty_wav(folder, "b.wav")
    write_empty_wav(folder, "c.wav", sampling_rate=48000)
    cfg["SoundDevice"]["c"] = {"file": "c.wav"}
    entries, problems = _load_audio_stimuli(cfg["SoundDevice"], folder)
    assert entries[1].empty and entries[1].signal is None
    assert entries[2].empty and entries[2].sampling_rate is None
    assert problems == ["id 'b': b.wav has no samples",
                        "id 'c': c.wav has no samples"]


def test_entry_without_file_is_a_problem(good_set):
    cfg, folder = good_set
    cfg["SoundDevice"]["c"] = {}
    cfg["SoundDevice"]["d"] = "d.wav"
    _, problems = _load_audio_stimuli(cfg["SoundDevice"], folder)
    assert len(problems) == 2
    assert all("`file:`" in problem for problem in problems)


def test_every_problem_is_collected_not_only_the_first(good_set):
    cfg, folder = good_set
    write_wav(folder, "a.wav", peak=1.2)
    write_wav(folder, "b.wav", sampling_rate=48000)
    cfg["SoundDevice"]["gone"] = {"file": "gone.wav"}
    _, problems = _load_audio_stimuli(cfg["SoundDevice"], folder)
    assert len(problems) == 3  # clipping, missing file, mixed rates


def cut_off_copy(folder, name, fraction):
    """Keep only ``fraction`` of a WAV's sample data, as a broken copy does."""
    raw = (folder / name).read_bytes()
    data = raw.index(b"data") + 8
    (folder / name).write_bytes(raw[:data + int((len(raw) - data) * fraction)])


@pytest.mark.parametrize("subtype", ["PCM_16", "DOUBLE"])
@pytest.mark.parametrize("fraction", [0.5, 0.01])
def test_cut_off_file_is_a_problem(good_set, subtype, fraction):
    cfg, folder = good_set
    signal = pf.Signal(0.1 * np.ones(44100), 44100)
    pf.io.write_audio(signal, folder / "b.wav", subtype=subtype)
    cut_off_copy(folder, "b.wav", fraction)
    entries, problems = _load_audio_stimuli(cfg["SoundDevice"], folder)
    assert len(problems) == 1
    assert "id 'b': b.wav is cut off" in problems[0]
    assert "of the 44100 samples" in problems[0]
    assert "of 1.000 s" in problems[0]
    assert entries[1].cut_off and not entries[0].cut_off


def test_complete_file_with_extra_chunks_is_not_cut_off(good_set):
    cfg, folder = good_set
    raw = (folder / "b.wav").read_bytes()
    # an odd-sized chunk before the data chunk needs its pad byte skipped
    extra = b"LIST" + (3).to_bytes(4, "little") + b"abc\0"
    data = raw.index(b"data")
    patched = raw[:data] + extra + raw[data:]
    size = (len(patched) - 8).to_bytes(4, "little")
    (folder / "b.wav").write_bytes(patched[:4] + size + patched[8:])
    entries, problems = _load_audio_stimuli(cfg["SoundDevice"], folder)
    assert problems == []
    assert entries[1].signal.n_samples == 441


def test_empty_block_is_a_problem(tmp_path):
    for block in ({}, None, ["a.wav"]):
        entries, problems = _load_audio_stimuli(block, tmp_path)
        assert entries == [] and len(problems) == 1


# -------------------------------------------------------- _used_stimulus_ids
def test_used_ids_from_abx_pairs():
    cfg = {"pairs": [{"a": "x", "b": "y", "name": "p"}, {"a": "x", "b": "z"}],
           "experiment": {"repetitions": 2}}
    assert [i for i, _ in _used_stimulus_ids(cfg)] == ["x", "y", "z"]


def test_used_ids_from_experiment_blocks_skip_a_missing_reference():
    cfg = {"experiment": [{"block": [
        {"block_name": "one"},
        {"section": {"section_name": "s1", "reference": 1, "test": [2, 3]}},
        {"section": {"section_name": "s2", "test": [3, 4]}},
        {"section": {"section_name": "s3", "reference": None, "test": 5}},
    ]}]}
    assert [i for i, _ in _used_stimulus_ids(cfg)] == [1, 2, 3, 4, 5]


def test_used_ids_from_staircase_trial():
    cfg = {"trial": {"task": "which?", "standard": 1, "levels": [2, 3]}}
    assert [i for i, _ in _used_stimulus_ids(cfg)] == [1, 2, 3]


def test_used_ids_tolerates_malformed_blocks():
    for cfg in (None, [], {"pairs": "x", "experiment": [None, {"block": 3}],
                           "trial": "t"}):
        assert _used_stimulus_ids(cfg) == []


def test_empty_ids_are_found_where_an_id_is_needed():
    cfg = {
        "pairs": [{"a": "x", "b": "y"}, {"a": None, "b": "y"}, {"a": "x"}],
        "experiment": [{"block": [{"section": {
            "section_name": "s1", "reference": None, "test": [1, None]}}]}],
        "trial": {"task": "which?", "standard": None, "levels": [2, None]},
    }
    assert _empty_stimulus_ids(cfg) == [
        "pair 2 under `pairs:` has an empty `a:`",
        "pair 3 under `pairs:` has an empty `b:`",
        "section 's1' `test:` has an empty item 2",
        "`trial.standard` is empty",
        "trial.levels has an empty item 2",
    ]
    assert None not in [i for i, _ in _used_stimulus_ids(cfg)]


def test_no_empty_ids_where_none_is_allowed():
    # a section without reference, and a trial block without a standard
    # (ABX and scale testing configs have `trial:` for the task only)
    cfg = {
        "experiment": [{"block": [{"section": {
            "section_name": "s1", "reference": None, "test": [1, 2]}}]}],
        "trial": {"task": "which?"},
    }
    assert _empty_stimulus_ids(cfg) == []
    for cfg in (None, [], {"pairs": "x", "experiment": [None, {"block": 3}],
                           "trial": "t"}):
        assert _empty_stimulus_ids(cfg) == []


# ------------------------------------------------------------- check_stimuli
def test_check_passes_and_reports_each_file(good_set, capsys):
    cfg, folder = good_set
    assert check_stimuli(cfg, folder) is True
    out = capsys.readouterr().out
    assert "a.wav" in out and "b.wav" in out and "44100 Hz" in out
    assert "All good" in out and "NOT ready" not in out


def test_check_accepts_a_config_path(good_set, tmp_path):
    import yaml
    cfg, folder = good_set
    path = tmp_path / "config.yml"
    path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    assert check_stimuli(path, folder) is True


def test_check_fails_and_lists_file_problems(good_set, capsys):
    cfg, folder = good_set
    write_wav(folder, "a.wav", peak=1.0)
    (folder / "b.wav").unlink()
    assert check_stimuli(cfg, folder) is False
    out = capsys.readouterr().out
    assert "<-- CLIPPING" in out and "MISSING" in out
    assert "NOT ready" in out and "All good" not in out


def test_check_fails_for_a_cut_off_file_and_shows_durations(good_set,
                                                           capsys):
    cfg, folder = good_set
    cut_off_copy(folder, "b.wav", 0.5)
    assert check_stimuli(cfg, folder) is False
    out = capsys.readouterr().out
    assert "0.010 s" in out  # a.wav, complete: 441 samples
    assert "0.005 s" in out and "<-- CUT OFF" in out
    assert "b.wav is cut off" in out and "NOT ready" in out


@pytest.mark.parametrize("extra, where", [
    ({"pairs": [{"a": "a", "b": "nope", "name": "bad pair"}]}, "bad pair"),
    ({"experiment": [{"block": [{"section": {
        "section_name": "bad section", "reference": "a",
        "test": ["b", "nope"]}}]}]}, "bad section"),
    ({"trial": {"standard": "a", "levels": ["b", "nope"]}}, "trial.levels"),
])
def test_check_fails_for_an_undefined_id(good_set, capsys, extra, where):
    cfg, folder = good_set
    cfg.pop("pairs")
    cfg.update(extra)
    assert check_stimuli(cfg, folder) is False
    out = capsys.readouterr().out
    assert "'nope'" in out and where in out
    assert "not defined under SoundDevice:" in out


@pytest.mark.parametrize("extra, where", [
    ({"pairs": [{"a": None, "b": "b"}]}, "pair 1 under `pairs:` has an empty `a:`"),
    ({"trial": {"standard": None, "levels": ["a", "b"]}}, "`trial.standard` is empty"),
])
def test_check_fails_for_an_empty_id(good_set, capsys, extra, where):
    # an empty id plays nothing, so the participant would hear silence
    cfg, folder = good_set
    cfg.pop("pairs")
    cfg.update(extra)
    assert check_stimuli(cfg, folder) is False
    out = capsys.readouterr().out
    assert where in out and "All good" not in out
    with pytest.raises(ValueError, match="give it a stimulus id"):
        check_stimuli(cfg, folder, strict=True)


def test_required_ids_override_the_config(good_set):
    cfg, folder = good_set
    assert check_stimuli(cfg, folder, required_ids=["a"]) is True
    assert check_stimuli(cfg, folder, required_ids=["a", "nope"]) is False


def test_numeric_id_matches_its_string_key(good_set):
    cfg, folder = good_set
    cfg["SoundDevice"] = {"1": {"file": "a.wav"}, 2: {"file": "b.wav"}}
    assert check_stimuli(cfg, folder, required_ids=[1, 2]) is True
    assert check_stimuli(cfg, folder, required_ids=[3]) is False


def test_check_says_when_no_ids_were_checked(good_set, capsys):
    cfg, folder = good_set
    cfg.pop("pairs")
    assert check_stimuli(cfg, folder) is True
    assert "ids were not checked" in capsys.readouterr().out


def test_strict_raises_with_every_problem(good_set):
    cfg, folder = good_set
    write_wav(folder, "a.wav", peak=1.0)
    cfg["pairs"].append({"a": "a", "b": "nope"})
    with pytest.raises(ValueError) as error:
        check_stimuli(cfg, folder, strict=True)
    assert "clips" in str(error.value) and "'nope'" in str(error.value)


def test_strict_does_not_raise_for_a_good_set(good_set):
    cfg, folder = good_set
    assert check_stimuli(cfg, folder, strict=True) is True


def test_check_needs_a_stimuli_dir_and_a_block(good_set):
    cfg, folder = good_set
    assert check_stimuli(cfg) is False
    assert check_stimuli({"pairs": cfg["pairs"]}, folder) is False


def test_check_rejects_an_unknown_output(good_set, capsys):
    cfg, folder = good_set
    cfg["output"] = "bluetooth"
    assert check_stimuli(cfg, folder) is False
    assert "unknown output backend" in capsys.readouterr().out


# ------------------------------------------------------------- output device
def test_check_asks_the_output_device_about_every_format(
        good_set, output_device, capsys):
    cfg, folder = good_set
    sf.write(folder / "b.wav", np.full((441, 2), 0.1), 44100)

    assert check_stimuli(cfg, folder, strict=True) is True
    # float32 is what sounddevice.play makes of the float64 samples
    assert output_device.asked == [(1, 44100, "float32"),
                                   (2, 44100, "float32")]
    assert "Output device: Fake speakers" in capsys.readouterr().out


def test_check_fails_for_more_channels_than_the_device_has(
        good_set, output_device):
    cfg, folder = good_set
    sf.write(folder / "b.wav", np.full((441, 4), 0.1), 44100)
    output_device.channels = 2

    with pytest.raises(ValueError) as error:
        check_stimuli(cfg, folder, strict=True)
    message = str(error.value)
    assert "id 'b': the output device 'Fake speakers' (2 channels)" in message
    assert "4 channel(s) at 44100 Hz (Invalid number of channels" in message


def test_check_fails_for_a_sampling_rate_the_device_refuses(
        good_set, output_device):
    cfg, folder = good_set
    output_device.refused_rates = (44100,)

    with pytest.raises(ValueError, match="id 'a', 'b': the output device .*"
                                         r"44100 Hz \(Invalid sample rate"):
        check_stimuli(cfg, folder, strict=True)


def test_check_fails_without_an_output_device(good_set, output_device):
    cfg, folder = good_set
    output_device.missing = True
    with pytest.raises(ValueError, match="there is no output device"):
        check_stimuli(cfg, folder, strict=True)


def test_a_device_check_that_cannot_run_is_a_note_and_no_problem(
        good_set, monkeypatch, capsys):
    cfg, folder = good_set

    def broken(*args, **kwargs):
        raise OSError("PortAudio library not found")

    monkeypatch.setattr("sounddevice.query_devices", broken)
    assert check_stimuli(cfg, folder, strict=True) is True
    assert "could not be checked (OSError: PortAudio library not found)" \
        in capsys.readouterr().out


def test_osc_output_asks_no_device(good_set, output_device):
    cfg, _ = good_set
    output_device.missing = True
    cfg.update(output="osc", OSCHandler={"stimuli": {
        "a": {"address": "/a"}, "b": {"address": "/b"}}})
    assert check_stimuli(cfg, strict=True) is True
    assert output_device.asked == []


# ----------------------------------------------------------------------- OSC
@pytest.fixture
def osc_cfg():
    return {
        "output": "osc",
        "OSCHandler": {"stimuli": {
            "a": {"address": "/play/a"}, "b": {"address": "/play/b"}}},
        "pairs": [{"a": "a", "b": "b", "name": "pair one"}],
    }


def test_osc_check_passes_without_files(osc_cfg, capsys):
    assert check_stimuli(osc_cfg) is True
    out = capsys.readouterr().out
    assert "/play/a" in out and "no files to check" in out


def test_osc_check_fails_for_a_missing_address(osc_cfg):
    osc_cfg["OSCHandler"]["stimuli"]["b"] = {"args": [1]}
    assert check_stimuli(osc_cfg) is False


def test_osc_check_fails_for_an_undefined_id(osc_cfg, capsys):
    osc_cfg["pairs"][0]["b"] = "nope"
    assert check_stimuli(osc_cfg) is False
    assert "not defined under OSCHandler.stimuli:" in capsys.readouterr().out


def test_osc_check_fails_without_stimuli(osc_cfg):
    osc_cfg["OSCHandler"] = {"ip": "127.0.0.1"}
    assert check_stimuli(osc_cfg) is False


@pytest.mark.parametrize("address", [1, None, "", "play"])
def test_osc_check_fails_for_an_address_that_is_not_an_osc_path(
        osc_cfg, address, capsys):
    osc_cfg["OSCHandler"]["stimuli"]["b"]["address"] = address
    with pytest.raises(ValueError, match="'b': address must"):
        check_stimuli(osc_cfg, strict=True)
    assert "INVALID" in capsys.readouterr().out


@pytest.mark.parametrize("key, value", [
    ("args", {"channel": 1}), ("args", [[1], {"x": 1}])])
def test_osc_check_fails_for_args_osc_cannot_send(osc_cfg, key, value):
    osc_cfg["OSCHandler"]["stimuli"]["a"][key] = value
    with pytest.raises(ValueError, match="'a': args must be a list"):
        check_stimuli(osc_cfg, strict=True)


def test_osc_check_fails_for_a_bad_stop_address_or_stop_args(osc_cfg):
    osc_cfg["OSCHandler"]["stop_address"] = 7
    osc_cfg["OSCHandler"]["stop_args"] = {"x": 1}
    with pytest.raises(ValueError) as error:
        check_stimuli(osc_cfg, strict=True)
    assert "stop_address must" in str(error.value)
    assert "stop_args must" in str(error.value)


@pytest.mark.parametrize("args", [1, "left", None, [1, "left"]])
def test_osc_check_accepts_one_value_or_a_list_for_args(osc_cfg, args,
                                                        capsys):
    osc_cfg["OSCHandler"]["stimuli"]["a"]["args"] = args
    osc_cfg["OSCHandler"]["stop_args"] = 0
    assert check_stimuli(osc_cfg, strict=True) is True
    if args == "left":  # shown as one argument, not split into characters
        assert "args=['left']" in capsys.readouterr().out


# ------------------------------------------------- the shipped demo configs
DEMOS = [
    ("abx.yml", "abx"),
    ("staircase_n_afc.yml", "staircase"),
    ("drag_and_drop_mushra.yml", "mushra"),
    ("scale_testing.yml", "scale_testing"),
]


@pytest.mark.parametrize("config_name, stimuli_folder", DEMOS)
def test_demo_config_and_stimuli_pass(configs, config_name, stimuli_folder,
                                      capsys):
    stimuli_dir = configs.parent / REPO_EXAMPLES / stimuli_folder
    assert check_stimuli(configs / config_name, stimuli_dir, strict=True)
    assert "ids were not checked" not in capsys.readouterr().out


@pytest.mark.parametrize("config_name, stimuli_folder", DEMOS)
def test_demo_config_passes_with_osc_output(configs, config_name,
                                            stimuli_folder):
    cfg = copy.deepcopy(read_config(configs / config_name))
    cfg["output"] = "osc"
    assert check_stimuli(cfg, strict=True)


# --------------------------------------------- SoundDevice shares the rules
def test_sounddevice_loads_a_good_set(good_set):
    cfg, folder = good_set
    handler = SoundDevice(stimuli=copy.deepcopy(cfg), base_dir=folder,
                          loop=False)
    assert handler.sampling_rate == 44100
    assert set(handler.stimuli) == {"a", "b"}
    assert all(isinstance(entry["signal"], pf.Signal)
               for entry in handler.stimuli.values())


def test_sounddevice_raises_once_with_every_problem(good_set):
    cfg, folder = good_set
    write_wav(folder, "a.wav", peak=1.0)
    write_wav(folder, "b.wav", sampling_rate=48000)
    cfg["SoundDevice"]["gone"] = {"file": "gone.wav"}
    with pytest.raises(ValueError) as error:
        SoundDevice(stimuli=cfg, base_dir=folder)
    message = str(error.value)
    assert "clips" in message
    assert "mixed sampling rates" in message
    assert "file not found" in message


def test_check_reports_a_file_without_samples(good_set, capsys):
    cfg, folder = good_set
    write_empty_wav(folder, "b.wav")
    assert check_stimuli(cfg, folder) is False
    out = capsys.readouterr().out
    assert "EMPTY   b.wav" in out
    assert "id 'b': b.wav has no samples" in out
    with pytest.raises(ValueError, match="b.wav has no samples"):
        check_stimuli(cfg, folder, strict=True)


def test_sounddevice_names_a_file_without_samples(good_set):
    cfg, folder = good_set
    write_empty_wav(folder, "b.wav")
    write_wav(folder, "a.wav", peak=1.0)
    with pytest.raises(ValueError) as error:
        SoundDevice(stimuli=cfg, base_dir=folder)
    message = str(error.value)
    assert "id 'b': b.wav has no samples" in message
    assert "clips" in message  # the other files are still checked


def test_sounddevice_refuses_a_cut_off_file(good_set):
    cfg, folder = good_set
    cut_off_copy(folder, "a.wav", 0.5)
    with pytest.raises(ValueError, match="a.wav is cut off"):
        SoundDevice(stimuli=cfg, base_dir=folder)


def test_sounddevice_and_check_agree(good_set):
    cfg, folder = good_set
    write_wav(folder, "a.wav", peak=1.0)
    assert check_stimuli(cfg, folder) is False
    with pytest.raises(ValueError):
        SoundDevice(stimuli=cfg, base_dir=folder)
