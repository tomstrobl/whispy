"""Offscreen tests for the run loops in ``whispy/runners.py``.

The run functions show blocking windows. Here a simulated participant
answers each window the moment it starts to wait, through the same private
handlers that the buttons call, so the loops run headless from start to end.
"""
from types import SimpleNamespace

import pandas as pd
import pytest
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QMainWindow

import whispy
from whispy import runners
from whispy.ui import (
    ABX, DragAndDropMUSHRA, ExperimentHost, InfoWindow, NAFC, ScaleTest)
from whispy.ui.base import _BaseUIWindow
from whispy.utils import ResultsAutosaver, read_config


class Participant:
    """Answers every blocking window and records what was shown."""

    def __init__(self, pump):
        self._pump = pump
        self.windows = []          # every window that waited for an answer
        self.answer_correctly = True

    def shown(self, cls):
        return [w for w in self.windows if isinstance(w, cls)]

    def answer(self, window):
        self._pump()
        self.windows.append(window)
        if isinstance(window, InfoWindow):
            window.continue_button.click()
        elif isinstance(window, ABX):
            for label in ("A", "B", "X"):
                window._on_play_clicked(label)
            wrong = "B" if window._correct == "A" else "A"
            window._on_answer_clicked(
                window._correct if self.answer_correctly else wrong)
            window._on_submit_clicked()
            assert window._rt is not None, "the ABX submit gate did not open"
        elif isinstance(window, NAFC):
            correct = window.screen["correct"]
            pairs = list(zip(window._choices, window._choice_buttons))
            # listen to every interval; the last click is the answer
            pairs.sort(key=lambda p: (p[0] == correct) == self.answer_correctly)
            for stimulus, button in pairs:
                window._on_choice_clicked(stimulus, button)
            window._on_submit_clicked()
            assert window._rt is not None, "the N-AFC submit gate did not open"
        elif isinstance(window, ScaleTest):
            window._on_play_clicked()
            for spec in window._questions:
                window._on_scale_button_clicked(spec, spec.minimum)
            window._on_submit_clicked()
            assert window._rt is not None, "the scale submit gate did not open"
        elif isinstance(window, DragAndDropMUSHRA):
            window._on_continue_clicked()   # the tests run MUSHRA with debug
            assert window._rt is not None, "the MUSHRA gate did not open"
        else:
            raise AssertionError(f"unexpected window {type(window).__name__}")
        self._pump()


@pytest.fixture
def participant(monkeypatch, pump):
    p = Participant(pump)
    monkeypatch.setattr(
        _BaseUIWindow, "wait_until_closed", lambda window: p.answer(window))
    return p


@pytest.fixture
def opened_hosts(monkeypatch):
    """The windows that the run functions opened themselves."""
    hosts = []

    def open_host(*args, **kwargs):
        host = ExperimentHost(*args, **kwargs)
        hosts.append(host)
        return host

    monkeypatch.setattr(runners, "ExperimentHost", open_host)
    yield hosts
    for host in hosts:
        if host.isVisible():
            host.close()


@pytest.fixture
def host(pump):
    h = ExperimentHost()
    pump()
    yield h
    if h.isVisible():
        h.close()
        pump()


@pytest.fixture
def abx(configs, stub_handler_cls):
    """Config path, handler and the first four screens of the shipped ABX."""
    path = str(configs / "abx.yml")
    handler = stub_handler_cls(list(read_config(path)["SoundDevice"]))
    return path, handler, whispy.abx_screens(path)[:4]


def fake_row(screen, host):
    return pd.DataFrame([{"trial_id": screen["trial_id"]}])


# ------------------------------------------------------------ the window
def test_without_parent_one_window_is_opened_and_closed(
        abx, participant, opened_hosts, pump):
    path, handler, screens = abx
    results = whispy.run_abx(screens, handler, path)
    pump()
    assert len(opened_hosts) == 1
    assert not opened_hosts[0].isVisible()
    # every trial was shown in that one window
    assert {w._host for w in participant.shown(ABX)} == {opened_hosts[0]}
    assert len(results) == len(screens)


def test_without_parent_the_open_host_of_the_notebook_stays_open(
        abx, participant, opened_hosts, host, pump):
    path, handler, screens = abx
    whispy.run_abx(screens, handler, path)
    pump()
    assert not opened_hosts[0].isVisible()
    assert host.isVisible()  # the thank-you cell still shows its screen there

    # it is still the one that a second welcome cell replaces
    second = ExperimentHost()
    pump()
    assert not host.isVisible()
    second.close()


def test_a_host_opened_during_a_run_does_not_close_the_window_of_the_run(
        abx, participant, opened_hosts, pump):
    path, handler, screens = abx
    others = []
    results = whispy.run_abx(
        screens, handler, path,
        after_trial=lambda _: others.append(ExperimentHost()))
    pump()
    assert len(results) == len(screens)
    assert [h.isVisible() for h in others] == [False] * 3 + [True]
    others[-1].close()


def test_with_parent_the_window_is_used_and_stays_open(
        abx, participant, opened_hosts, host, pump):
    path, handler, screens = abx
    whispy.run_abx(screens, handler, path, parent=host)
    pump()
    assert opened_hosts == []
    assert host.isVisible()
    assert {w._host for w in participant.shown(ABX)} == {host}


def test_own_window_uses_the_ui_block_of_the_config(
        abx, participant, opened_hosts, pump):
    path, handler, screens = abx
    cfg = dict(read_config(path))
    cfg["ui"] = {**cfg.get("ui", {}), "window_size": [640, 480]}
    whispy.run_abx(screens[:1], handler, cfg)
    assert (opened_hosts[0].width(), opened_hosts[0].height()) == (640, 480)


@pytest.mark.parametrize("error", [RuntimeError, KeyboardInterrupt])
@pytest.mark.parametrize("with_parent", [True, False])
def test_an_error_in_a_trial_closes_the_window(
        abx, opened_hosts, host, pump, error, with_parent):
    path, handler, screens = abx

    def failing_trial(screen, parent):
        if screen["trial_id"] == 3:
            raise error("stop")
        return fake_row(screen, parent)

    with pytest.raises(error) as raised:
        whispy.run_abx(screens, handler, path, run_trial=failing_trial,
                       parent=host if with_parent else None)
    pump()
    window = host if with_parent else opened_hosts[0]
    assert not window.isVisible()
    # the two completed trials are not lost
    assert list(raised.value.partial_results["trial_id"]) == [1, 2]


def test_an_error_in_after_trial_closes_the_window(abx, host, pump):
    path, handler, screens = abx

    def failing_save(results):
        raise OSError("disk full")

    with pytest.raises(OSError):
        whispy.run_abx(screens, handler, path, parent=host,
                       run_trial=fake_row, after_trial=failing_save)
    pump()
    assert not host.isVisible()


def test_a_window_that_cannot_be_built_closes_the_host(
        abx, monkeypatch, opened_hosts, pump):
    path, handler, screens = abx

    def broken_window(**kwargs):
        raise ValueError("bad config")

    monkeypatch.setattr(runners, "ABX", broken_window)
    with pytest.raises(ValueError, match="bad config"):
        whispy.run_abx(screens, handler, path)
    pump()
    assert not opened_hosts[0].isVisible()


def test_a_failing_close_does_not_hide_the_error(abx, pump):
    path, handler, screens = abx

    class BrokenHost:
        def close(self):
            raise RuntimeError("close failed")

    def failing_trial(screen, parent):
        raise ValueError("the real problem")

    with pytest.raises(ValueError, match="the real problem"):
        whispy.run_abx(screens, handler, path, parent=BrokenHost(),
                       run_trial=failing_trial)


def test_no_screens_gives_empty_results_and_no_open_window(
        abx, opened_hosts, pump):
    path, handler, _ = abx
    results = whispy.run_abx([], handler, path)
    pump()
    assert isinstance(results, pd.DataFrame) and results.empty
    assert not opened_hosts[0].isVisible()


# --------------------------------------------------------------- the hooks
def test_after_trial_gets_the_growing_results(abx, participant, host):
    path, handler, screens = abx
    seen = []
    results = whispy.run_abx(screens, handler, path, parent=host,
                             after_trial=lambda df: seen.append(len(df)))
    assert seen == list(range(1, len(screens) + 1))
    assert len(results) == len(screens)


def test_autosaver_file_matches_the_results(abx, participant, host, tmp_path):
    path, handler, screens = abx
    saver = ResultsAutosaver("abx", results_dir=tmp_path)
    results = whispy.run_abx(screens, handler, path, parent=host,
                             after_trial=saver.save)
    on_disk = pd.read_csv(saver.path)
    assert list(on_disk["trial_id"]) == list(results["trial_id"])
    assert list(on_disk["selected"]) == list(results["selected"])


def test_custom_run_trial_gets_the_screen_and_the_window(abx, host):
    path, handler, screens = abx
    calls = []

    def my_trial(screen, parent):
        calls.append((screen["trial_id"], parent))
        return fake_row(screen, parent)

    results = whispy.run_abx(screens, handler, path, parent=host,
                             run_trial=my_trial)
    assert calls == [(s["trial_id"], host) for s in screens]
    assert list(results["trial_id"]) == [s["trial_id"] for s in screens]


def test_run_trial_must_return_a_dataframe(abx, host, pump):
    path, handler, screens = abx
    with pytest.raises(TypeError, match="DataFrame"):
        whispy.run_abx(screens, handler, path, parent=host,
                       run_trial=lambda screen, parent: True)
    pump()
    assert not host.isVisible()


# --------------------------------------------------------------------- ABX
@pytest.mark.parametrize("answer_correctly", [True, False])
def test_abx_results_hold_what_the_participant_did(
        abx, participant, host, answer_correctly):
    path, handler, screens = abx
    participant.answer_correctly = answer_correctly
    results = whispy.run_abx(screens, handler, path, parent=host)
    assert list(results.index) == list(range(len(screens)))
    assert list(results["trial_id"]) == [s["trial_id"] for s in screens]
    assert list(results["x"]) == [s["x"] for s in screens]
    assert list(results["correct_bool"]) == [answer_correctly] * len(screens)
    assert results["rt"].notna().all()
    # every interval of every trial was played
    assert len(handler.plays) == 3 * len(screens)


# ------------------------------------------------------------ scale testing
def test_scale_test_results_are_the_same_as_the_accumulated_ones(
        configs, stub_handler_cls, participant, host):
    path = str(configs / "scale_testing.yml")
    cfg = read_config(path)
    handler = stub_handler_cls(list(cfg["SoundDevice"]))
    screens = whispy.scale_test_screens(cfg, random_seed=1)

    results = whispy.run_scale_test(screens, handler, path, parent=host)

    assert len(results) == len(screens) * len(cfg["questions"])
    assert list(results.index) == list(range(len(results)))
    assert list(results["stimulus"].unique()) == [s["stimulus"] for s in screens]
    # the windows' own accumulation gives the same table
    accumulated = None
    for window in participant.shown(ScaleTest):
        accumulated = window.get_results(accumulated)
    assert list(results.columns) == list(accumulated.columns)
    assert results.astype(object).equals(accumulated.astype(object))


# ------------------------------------------------------------------ MUSHRA
@pytest.fixture
def mushra(configs, stub_handler_cls):
    cfg = read_config(str(configs / "drag_and_drop_mushra.yml"))
    handler = stub_handler_cls(list(cfg["SoundDevice"]))
    return cfg, handler, whispy.mushra_screens(cfg, random_seed=1)


def test_mushra_results_are_the_same_as_the_accumulated_ones(
        mushra, participant, host):
    cfg, handler, screens = mushra
    results = whispy.run_mushra(screens, handler, cfg, parent=host, debug=True)

    assert len(results) == sum(len(s["test"]) for s in screens)
    assert "progress" not in results.columns
    accumulated = None
    for window in participant.shown(DragAndDropMUSHRA):
        accumulated = window.get_results(accumulated)
    assert list(results.columns) == list(accumulated.columns)
    assert results.astype(object).equals(accumulated.astype(object))


def test_mushra_announces_each_new_block_in_the_same_window(
        mushra, participant, host):
    cfg, handler, screens = mushra
    whispy.run_mushra(screens, handler, cfg, parent=host, debug=True)

    infos = participant.shown(InfoWindow)
    assert len(infos) == sum(bool(s["block_changed"]) for s in screens) > 0
    assert {w._host for w in infos} == {host}
    # each info screen comes directly before the first screen of its block
    for index, window in enumerate(participant.windows):
        if isinstance(window, InfoWindow):
            following = participant.windows[index + 1]
            assert isinstance(following, DragAndDropMUSHRA)
            assert following.screen["block_changed"]


def block_messages(monkeypatch, mushra, host, ui):
    cfg, handler, screens = mushra
    cfg = {**cfg, "ui": {**cfg["ui"], **ui}}
    texts = []

    def info_window(text, **kwargs):
        # stands in for an info screen that the participant continued
        texts.append(text)
        return SimpleNamespace(released=True)

    monkeypatch.setattr(runners, "InfoWindow", info_window)
    whispy.run_mushra(screens, handler, cfg, parent=host, debug=True)
    first = next(s for s in screens if s["block_changed"])
    return texts, first


def test_mushra_block_message_of_the_shipped_config(
        monkeypatch, mushra, participant, host):
    texts, first = block_messages(monkeypatch, mushra, host, {})
    assert texts[0] == f"Please rate the {first['attribute']} next."


def test_mushra_block_message_comes_from_the_config(
        monkeypatch, mushra, participant, host):
    texts, first = block_messages(
        monkeypatch, mushra, host,
        {"block_message": "Next: {attribute} ({block_name}) {unknown}"})
    assert texts[0] == (
        f"Next: {first['attribute']} ({first['block_name']}) {{unknown}}")


@pytest.mark.parametrize("value", [None, "", "  "])
def test_mushra_no_block_message_when_the_key_is_empty(
        monkeypatch, mushra, participant, host, value):
    texts, _ = block_messages(
        monkeypatch, mushra, host, {"block_message": value})
    assert texts == []


def test_mushra_broken_block_message_falls_back_to_the_default(
        monkeypatch, mushra, participant, host):
    texts, first = block_messages(
        monkeypatch, mushra, host, {"block_message": "Rate {attribute"})
    assert texts[0] == f"Please rate the {first['attribute']} next."


# --------------------------------------------------------------- staircase
@pytest.fixture
def staircase_setup(configs, stub_handler_cls):
    path = str(configs / "staircase_n_afc.yml")
    handler = stub_handler_cls(list(read_config(path)["SoundDevice"]))
    return path, handler


def test_staircase_runs_to_the_end_in_one_window(
        staircase_setup, participant, opened_hosts, pump):
    path, handler = staircase_setup
    staircase = whispy.Staircase.from_config(path, max_trials=6)
    results = whispy.run_staircase(staircase, handler, path)
    pump()
    assert staircase.finished
    assert len(results) == 6 == len(participant.shown(NAFC))
    assert results.equals(staircase.get_results())
    assert list(results["correct"]) == [True] * 6
    assert len(opened_hosts) == 1 and not opened_hosts[0].isVisible()
    assert {w._host for w in participant.shown(NAFC)} == {opened_hosts[0]}


def test_staircase_follows_the_answers_of_the_participant(
        staircase_setup, participant, host):
    path, handler = staircase_setup
    participant.answer_correctly = False
    staircase = whispy.Staircase.from_config(path, max_trials=4)
    results = whispy.run_staircase(staircase, handler, path, parent=host)
    assert list(results["correct"]) == [False] * 4
    assert host.isVisible()


def test_staircase_after_trial_and_custom_run_trial(staircase_setup, host):
    path, handler = staircase_setup
    staircase = whispy.Staircase.from_config(path, max_trials=5)
    seen, parents = [], []

    def my_trial(screen, parent):
        parents.append(parent)
        return True

    whispy.run_staircase(staircase, handler, path, parent=host,
                         run_trial=my_trial,
                         after_trial=lambda df: seen.append(len(df)))
    assert seen == [1, 2, 3, 4, 5]
    assert parents == [host] * 5


@pytest.mark.parametrize("error", [RuntimeError, KeyboardInterrupt])
@pytest.mark.parametrize("with_parent", [True, False])
def test_staircase_error_closes_the_window_and_keeps_the_history(
        staircase_setup, opened_hosts, host, pump, error, with_parent):
    path, handler = staircase_setup
    staircase = whispy.Staircase.from_config(path)
    answers = iter([True, True])

    def failing_trial(screen, parent):
        try:
            return next(answers)
        except StopIteration:    # the third trial fails
            raise error("stop") from None

    with pytest.raises(error):
        whispy.run_staircase(staircase, handler, path, run_trial=failing_trial,
                             parent=host if with_parent else None)
    pump()
    window = host if with_parent else opened_hosts[0]
    assert not window.isVisible()
    assert len(staircase.get_results()) == 2


@pytest.mark.parametrize("with_parent", [True, False])
@pytest.mark.parametrize("finished", [True, False])
def test_a_used_staircase_is_refused_before_anything_is_shown(
        staircase_setup, participant, opened_hosts, host, pump, tmp_path,
        finished, with_parent):
    path, handler = staircase_setup
    staircase = whispy.Staircase.from_config(path, max_trials=3)
    for _ in range(3 if finished else 2):    # the trials of an earlier run
        staircase.next_screen()
        staircase.update(True)
    before = staircase.get_results()
    # as in the full experiment: the file is reserved before the run
    autosaver = ResultsAutosaver("staircase_n_afc", results_dir=tmp_path)

    with pytest.raises(RuntimeError, match="Staircase.from_config"):
        whispy.run_staircase(staircase, handler, path,
                             parent=host if with_parent else None,
                             after_trial=autosaver.save)
    pump()
    assert participant.windows == [] and opened_hosts == []
    # like after any other error, a parent does not stay on the screen
    assert host.isVisible() is not with_parent
    pd.testing.assert_frame_equal(staircase.get_results(), before)
    assert autosaver.path.read_text() == ""    # no row of the earlier run


# ---------------------------------------------- a window that is closed
@pytest.fixture
def closing_participant(monkeypatch, pump):
    """Answers the first ``answered`` windows, then clicks the close button."""
    p = Participant(pump)
    p.answered = 2
    original = _BaseUIWindow.wait_until_closed

    def wait(window):
        if len(p.windows) < p.answered:
            p.answer(window)
            return window.released
        p.windows.append(window)
        # what the close button does with debug=True: a plain close
        QTimer.singleShot(0, lambda: QMainWindow.close(window._host))
        # a loop that the close did not end fails the test, it does not hang
        QTimer.singleShot(5000, window.unblock)
        return original(window)

    monkeypatch.setattr(_BaseUIWindow, "wait_until_closed", wait)
    return p


@pytest.fixture
def debug_host(pump):
    h = ExperimentHost(debug=True)
    pump()
    yield h
    if h.isVisible():
        h.close()
        pump()


@pytest.fixture
def closed_host(pump):
    """A host that was closed before the run, as by the thank-you cell."""
    h = ExperimentHost()
    pump()
    h.close()
    pump()
    return h


@pytest.mark.parametrize("with_parent", [True, False])
def test_a_window_closed_during_a_trial_stops_the_run(
        abx, closing_participant, opened_hosts, debug_host, pump,
        with_parent):
    path, handler, screens = abx
    saves = []
    with pytest.raises(whispy.WindowClosedError) as info:
        whispy.run_abx(screens, handler, path, debug=True,
                       parent=debug_host if with_parent else None,
                       after_trial=lambda r: saves.append(len(r)))
    pump()
    window = debug_host if with_parent else opened_hosts[0]
    assert not window.isVisible()
    assert len(closing_participant.shown(ABX)) == 3
    partial = info.value.partial_results
    assert len(partial) == 2 and partial["selected"].notna().all()
    assert saves == [1, 2]


def test_a_closed_parent_stops_the_run_before_the_first_trial(
        abx, closed_host, pump):
    path, handler, screens = abx
    saves = []
    with pytest.raises(whispy.WindowClosedError, match="new ExperimentHost"):
        whispy.run_abx(screens, handler, path, parent=closed_host,
                       after_trial=lambda r: saves.append(len(r)))
    pump()
    assert not closed_host.isVisible()
    assert saves == []
    assert handler.plays == []


def test_a_closed_parent_stops_mushra_at_the_block_message(
        mushra, closed_host, pump):
    cfg, handler, screens = mushra
    with pytest.raises(whispy.WindowClosedError, match="info screen"):
        whispy.run_mushra(screens, handler, cfg, parent=closed_host)


@pytest.mark.parametrize("with_parent", [True, False])
def test_a_staircase_window_closed_during_a_trial_stops_the_run(
        staircase_setup, closing_participant, opened_hosts, debug_host, pump,
        with_parent):
    path, handler = staircase_setup
    staircase = whispy.Staircase.from_config(path)
    saves = []
    with pytest.raises(whispy.WindowClosedError):
        whispy.run_staircase(staircase, handler, path, debug=True,
                             parent=debug_host if with_parent else None,
                             after_trial=lambda r: saves.append(len(r)))
    pump()
    window = debug_host if with_parent else opened_hosts[0]
    assert not window.isVisible()
    assert len(closing_participant.shown(NAFC)) == 3
    assert list(staircase.get_results()["correct"]) == [True, True]
    assert saves == [1, 2]


def test_a_closed_parent_stops_the_staircase_before_the_first_trial(
        staircase_setup, closed_host, pump):
    path, handler = staircase_setup
    staircase = whispy.Staircase.from_config(path)
    with pytest.raises(whispy.WindowClosedError, match="N-AFC trial"):
        whispy.run_staircase(staircase, handler, path, parent=closed_host)
    assert len(staircase.get_results()) == 0
    assert handler.plays == []


def test_released_tells_a_submit_from_a_closed_window(abx_screen, configs,
                                                       stub_handler_cls, pump):
    handler = stub_handler_cls(["1", "2", "3"])
    window = ABX(screen=abx_screen, stimuli_handler=handler,
                 abx_config=str(configs / "abx.yml"), blocking=False,
                 debug=True)
    pump()
    assert window.released is False
    window.close()
    pump()
    assert window.wait_until_closed() is False   # not open: returns at once
    assert window.released is False
    window.unblock()
    assert window.released is True


# ------------------------------------------------------ simulated listener
def simulation_config(**rule):
    return {
        "test": {"n_choices": 2},
        "trial": {"task": "t", "standard": "ref",
                  "levels": ["l1", "l2", "l3", "l4", "l5"]},
        "staircase": rule,
    }


def test_simulation_returns_a_finished_staircase(configs):
    staircase = whispy.simulate_staircase(
        str(configs / "staircase_n_afc.yml"))
    assert staircase.finished
    assert len(staircase.get_results()) > 0
    assert staircase.threshold() is not None


def test_simulation_is_the_same_for_the_same_seed():
    cfg = simulation_config(start_index=-1)
    first = whispy.simulate_staircase(cfg, seed=3).get_results()
    again = whispy.simulate_staircase(cfg, seed=3).get_results()
    other = [
        list(whispy.simulate_staircase(cfg, seed=s).get_results()["correct"])
        for s in range(10)]
    assert list(first["correct"]) == list(again["correct"])
    assert list(first["level"]) == list(again["level"])
    assert len({tuple(o) for o in other}) > 1


def test_simulation_uses_p_correct_for_each_level():
    cfg = simulation_config(start_index=-1, max_trials=12, max_reversals=99)
    levels = cfg["trial"]["levels"]
    always = whispy.simulate_staircase(cfg, p_correct=dict.fromkeys(levels, 1))
    never = whispy.simulate_staircase(cfg, p_correct=dict.fromkeys(levels, 0))
    assert always.get_results()["correct"].all()
    assert always.current_level == "l1"       # walked down to the hardest
    assert not never.get_results()["correct"].any()
    assert never.current_level == "l5"        # stayed at the easiest


def test_simulation_passes_overrides_to_the_staircase():
    staircase = whispy.simulate_staircase(
        simulation_config(), max_trials=7, max_reversals=99)
    assert len(staircase.get_results()) == 7


@pytest.mark.parametrize("p_correct, message", [
    ({"l1": 0.5}, "no entry"),
    ({"l1": 0.5, "l2": 0.5, "l3": 0.5, "l4": 0.5, "l5": 1.5}, "between 0 and 1"),
])
def test_simulation_rejects_a_bad_p_correct(p_correct, message):
    with pytest.raises(ValueError, match=message):
        whispy.simulate_staircase(simulation_config(), p_correct=p_correct)
