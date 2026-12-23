"""A sound that cannot be played never stops the participant, but is reported.

Every test UI swallows an error of the handler's ``play``: the participant
sees nothing and can submit. The experimenter must still see it in the
notebook, also without ``debug``. The tests use the real handler and the demo
WAVs with a ``sounddevice.play`` that refuses every sound.
"""
import sys

import pytest
import sounddevice

import whispy
from whispy.interfaces import OSCHandler, build_stimuli_handler
from whispy.ui import ABX, DragAndDropMUSHRA, ExperimentHost, NAFC, ScaleTest
from whispy.utils import read_config

from conftest import REPO, drag_tile

DEMO = REPO / "examples" / "demo_stimuli"
REASON = "Invalid number of channels"


@pytest.fixture(autouse=True)
def refused(monkeypatch):
    """The sound device refuses every sound; returns the refused calls."""
    calls = []

    def play(*args, **kwargs):
        calls.append(args)
        raise sounddevice.PortAudioError(REASON)

    monkeypatch.setattr(sounddevice, "play", play)
    monkeypatch.setattr(sounddevice, "stop", lambda *args, **kwargs: None)
    return calls


@pytest.fixture
def host(pump):
    window = ExperimentHost()
    pump()
    yield window
    window.close()
    pump()


def _abx(configs, host, handler=None, trial=None):
    path = str(configs / "abx.yml")
    handler = handler or build_stimuli_handler(path, DEMO / "abx", loop=False)
    trial = trial or whispy.abx_screens(path)[0]
    ui = ABX(screen=trial, stimuli_handler=handler, abx_config=path,
             blocking=False, parent=host)
    for label in ("A", "B", "X"):
        ui._on_play_clicked(label)
    ui._on_answer_clicked("A")
    ui._on_submit_clicked()
    return ui, [trial["a"], trial["b"]]


def _nafc(configs, host):
    path = str(configs / "staircase_n_afc.yml")
    staircase = whispy.Staircase.from_config(path)
    trial = staircase.next_screen()
    ui = NAFC(screen=trial, n_afc_config=path, blocking=False, parent=host,
              stimuli_handler=build_stimuli_handler(
                  path, DEMO / "staircase", loop=False))
    for button, stimulus in zip(ui._choice_buttons, ui._choices):
        ui._on_choice_clicked(stimulus, button)
    ui._on_submit_clicked()
    return ui, trial["test"]


def _scale_test(configs, host):
    cfg = read_config(str(configs / "scale_testing.yml"))
    cfg["questions"] = [{"id": "q", "prompt": "?", "scale_type": "likert",
                         "scale_range": [1, 5]}]
    cfg.pop("per_stimulus_questions", None)
    trial = whispy.scale_test_screens(cfg)[0]
    ui = ScaleTest(screen=trial, scale_test_config=cfg, blocking=False,
                   parent=host, stimuli_handler=build_stimuli_handler(
                       cfg, DEMO / "scale_testing", loop=False))
    ui._on_play_clicked()
    ui._answers["q"] = 3
    ui._on_submit_clicked()
    return ui, [trial["stimulus"]]


def _mushra(configs, host):
    path = str(configs / "drag_and_drop_mushra.yml")
    trial = whispy.mushra_screens(path)[0]
    ui = DragAndDropMUSHRA(
        screen=trial, drag_and_drop_mushra=path, blocking=False, parent=host,
        stimuli_handler=build_stimuli_handler(path, DEMO / "mushra"))
    view = ui.drag_area.view
    for name in list(view._tiles):
        view._set_active_tile(name, allow_reference_fallback=False)
        if name != view._neutral_tile_name:
            drag_tile(view, name)
    ui._on_continue_clicked()
    return ui, [trial["reference"], *trial["test"]]


@pytest.mark.parametrize("show", [_abx, _nafc, _scale_test, _mushra])
def test_a_failed_play_is_reported_and_the_participant_can_submit(
        show, configs, host, pump, capsys):
    ui, stimuli = show(configs, host)
    pump()

    assert ui.released
    assert len(ui.get_results()) >= 1
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == len(set(lines))
    for stimulus in stimuli:
        line = [l for l in lines if f"stimulus {stimulus!r} " in l]
        assert len(line) == 1
        assert "could not be played on screen 1," in line[0]
        assert REASON in line[0]


def test_a_sound_that_fails_again_and_again_does_not_flood(
        configs, host, capsys):
    path = str(configs / "abx.yml")
    handler = build_stimuli_handler(path, DEMO / "abx", loop=False)
    ui, stimuli = _abx(configs, host, handler)
    capsys.readouterr()

    # the count goes on in the next screen of the same window
    ui, stimuli = _abx(configs, host, handler)
    assert capsys.readouterr().err == ""
    for _ in range(100):
        ui._play_stimulus(stimuli[0])
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 2
    assert "(10 times now)" in lines[0] and "(100 times now)" in lines[1]


def test_another_reason_and_another_window_are_reported_again(
        configs, host, pump, capsys, monkeypatch):
    path = str(configs / "abx.yml")
    handler = build_stimuli_handler(path, DEMO / "abx", loop=False)
    ui, stimuli = _abx(configs, host, handler)
    capsys.readouterr()

    # a second run opens a new window: its cell must show the failures too
    second = ExperimentHost()
    try:
        _abx(configs, second, handler)
        assert REASON in capsys.readouterr().err
    finally:
        second.close()
        pump()

    def gone(*args, **kwargs):
        raise sounddevice.PortAudioError("Device unavailable")

    monkeypatch.setattr(sounddevice, "play", gone)
    ui._play_stimulus(stimuli[0])
    assert "Device unavailable" in capsys.readouterr().err


def test_a_report_that_cannot_be_printed_does_not_stop_the_participant(
        configs, host, monkeypatch):
    class Closed:
        def write(self, text):
            raise ValueError("I/O operation on closed file")

        flush = write

    monkeypatch.setattr(sys, "stderr", Closed())
    ui, _ = _abx(configs, host)
    assert ui.released


def test_osc_ids_in_quotes_are_found_by_a_trial_plan_with_numbers(
        configs, host, monkeypatch, capsys):
    sent = []

    class Client:
        def __init__(self, ip, port):
            pass

        def send_message(self, address, args):
            sent.append(args[0])

    monkeypatch.setattr(
        "whispy.interfaces.stimuli_handlers.SimpleUDPClient", Client)
    handler = OSCHandler({"OSCHandler": {"stimuli": {
        "1": {"address": "/play", "args": [1]},
        "2": {"address": "/play", "args": [2]}}}})
    trial = whispy.abx_screens({"trial": {"task": "Which matches X?"},
                                "pairs": [{"a": 1, "b": 2}]})[0]

    _abx(configs, host, handler, trial)

    assert len(sent) == 3 and set(sent) == {1, 2}
    assert capsys.readouterr().err == ""
