"""Tests for the Staircase: the adaptive rule, the run loop and its hooks (no GUI)."""
import random

import numpy as np
import pandas as pd
import pytest

import whispy
from whispy.utils import ResultsAutosaver, read_config


@pytest.fixture
def staircase(configs):
    """The staircase of the shipped config, built as the notebooks build it."""
    return whispy.Staircase.from_config(str(configs / "staircase_n_afc.yml"))


def make_observer(seed=0, p_correct=0.7):
    rng = random.Random(seed)

    def run_trial(screen):
        return rng.random() < p_correct

    return run_trial


def test_run_completes_and_logs_history(staircase):
    results = staircase.run(make_observer())
    assert isinstance(results, pd.DataFrame)
    assert len(results) > 0
    assert staircase.finished


def test_after_trial_called_once_per_trial_with_growing_history(staircase):
    seen = []
    results = staircase.run(make_observer(),
                            after_trial=lambda df: seen.append(len(df)))
    assert seen == list(range(1, len(results) + 1))


def test_after_trial_autosave_matches_final_history(staircase, tmp_path):
    saver = ResultsAutosaver("staircase_n_afc", results_dir=tmp_path)
    results = staircase.run(make_observer(), after_trial=saver.save)
    on_disk = pd.read_csv(saver.path)
    assert len(on_disk) == len(results)


# -------------------------------------------------------- a used staircase
def stop_in_trial(number):
    """A run_trial that answers correctly and raises in trial ``number``."""
    trials = iter(range(1, number))

    def run_trial(screen):
        if next(trials, None) is None:
            raise RuntimeError("stopped")
        return True

    return run_trial


@pytest.mark.parametrize("finished", [False, True])
def test_run_refuses_a_staircase_that_has_trials(staircase, finished):
    if finished:
        staircase.run(make_observer())
    else:
        with pytest.raises(RuntimeError, match="stopped"):
            staircase.run(stop_in_trial(6))
    before = staircase.get_results()
    shown, saved = [], []

    with pytest.raises(RuntimeError) as error:
        staircase.run(lambda screen: bool(shown.append(screen)),
                      after_trial=saved.append)

    assert shown == [] and saved == []
    pd.testing.assert_frame_equal(staircase.get_results(), before)
    # the message says what happened and what to do
    for words in (f"{len(before)} trial(s)", "Staircase.from_config",
                  "restart the kernel", "staircase.get_results()"):
        assert words in str(error.value)


def test_run_refuses_a_staircase_that_a_manual_loop_started(staircase):
    staircase.next_screen()
    staircase.update(True)
    with pytest.raises(RuntimeError, match="already has 1 trial"):
        staircase.run(make_observer())
    # the manual loop itself may go on
    staircase.next_screen()
    staircase.update(True)
    assert len(staircase.get_results()) == 2


def test_run_starts_after_a_stop_before_the_first_answer(staircase):
    with pytest.raises(RuntimeError, match="stopped"):
        staircase.run(stop_in_trial(1))
    assert len(staircase.run(make_observer())) > 0  # there is nothing to mix


# ------------------------------------------------------------ adaptive rule
# The expected tracks below are worked out by hand from the rule (Levitt,
# 1971), not copied from a run. One line is one trial:
# (answer correct, level_index presented, step taken, reversal).
C, W = True, False

# The rule of configs/staircase_n_afc.yml: 1-up/2-down on 11 levels (ids 2 to
# 12), start at the easiest (index 10), step 2 until 2 reversals have
# occurred and step 1 after that, stop at 6 reversals or 20 trials.
CONFIG_TRACK = [
    (C, 10, "", False),
    (C, 10, "down", False),     # first step: no direction to reverse yet
    (C, 8, "", False),          # big step of 2
    (C, 8, "down", False),
    (W, 6, "up", True),         # reversal 1, still a big step
    (C, 8, "", False),
    (C, 8, "down", True),       # reversal 2, from here the step is 1
    (W, 7, "up", True),         # reversal 3
    (W, 8, "up", False),        # same direction: no reversal
    (C, 9, "", False),
    (C, 9, "down", True),       # reversal 4
    (C, 8, "", False),
    (W, 8, "up", True),         # reversal 5, and the correct count restarts
    (C, 9, "", False),
    (W, 9, "up", False),        # the single correct answer before it is lost
    (W, 10, "up", False),       # already the easiest level: stays at 10
    (C, 10, "", False),
    (C, 10, "down", True),      # reversal 6: the run stops here
]

# Another rule: 2-up/3-down on 6 numeric levels, start at index 3, a constant
# step of 1, stop at 3 reversals.
OTHER_LEVELS = [10, 20, 30, 40, 50, 60]
OTHER_RULE = dict(n_up=2, n_down=3, step=1, start_index=3, max_reversals=3,
                  max_trials=30)
OTHER_TRACK = [
    (C, 3, "", False),
    (C, 3, "", False),
    (C, 3, "down", False),
    (W, 2, "", False),
    (C, 2, "", False),          # a correct answer restarts the wrong count
    (W, 2, "", False),
    (W, 2, "up", True),         # reversal 1
    (W, 3, "", False),
    (W, 3, "up", False),
    (C, 4, "", False),
    (C, 4, "", False),
    (C, 4, "down", True),       # reversal 2
    (C, 3, "", False),
    (C, 3, "", False),
    (C, 3, "down", False),
    (W, 2, "", False),
    (W, 2, "up", True),         # reversal 3: the run stops here
]


def drive(staircase, answers):
    """Answer one trial per entry and check that the run ends with the last."""
    for number, correct in enumerate(answers, start=1):
        assert not staircase.finished, f"stopped before trial {number}"
        staircase.next_screen()
        staircase.update(correct)
    assert staircase.finished, f"still running after trial {len(answers)}"
    return staircase.get_results()


def assert_track(results, track, levels):
    """Compare every trial of the results with the hand-made track."""
    assert results["trial"].tolist() == list(range(1, len(track) + 1))
    assert results["correct"].tolist() == [row[0] for row in track]
    assert results["level_index"].tolist() == [row[1] for row in track]
    assert results["level"].tolist() == [levels[row[1]] for row in track]
    assert results["step"].tolist() == [row[2] for row in track]
    assert results["reversal"].tolist() == [row[3] for row in track]


def test_config_rule_steps_reverses_and_stops_at_max_reversals(staircase):
    levels = list(range(2, 13))
    results = drive(staircase, [row[0] for row in CONFIG_TRACK])

    assert_track(results, CONFIG_TRACK, levels)
    assert len(results) == 18
    assert staircase.n_reversals == 6
    assert staircase.reversal_levels() == [8, 10, 9, 11, 10, 12]
    # the mean of the last 4 reversals (reversals_for_threshold: 4)
    assert staircase.threshold() == pytest.approx(10.5)
    # the last step is still applied
    assert staircase.current_index == 9


def test_config_rule_through_run_asks_for_no_trial_after_the_stop(staircase):
    answers = iter([row[0] for row in CONFIG_TRACK])
    shown = []

    def run_trial(screen):
        shown.append(screen["progress"])
        return next(answers)  # one trial too many raises StopIteration

    results = staircase.run(run_trial)

    assert_track(results, CONFIG_TRACK, list(range(2, 13)))
    assert shown == [{"current": n, "total": 20} for n in range(1, 19)]


def test_config_rule_stops_at_max_trials_and_stays_at_the_hardest_level(
        staircase):
    results = drive(staircase, [C] * 20)

    # two correct answers per step down, 2 levels per step, never below 0
    assert results["level_index"].tolist() == [
        10, 10, 8, 8, 6, 6, 4, 4, 2, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    assert results["step"].tolist() == ["", "down"] * 10
    assert not results["reversal"].any()
    assert staircase.n_reversals == 0
    assert staircase.threshold() is None
    assert staircase.current_index == 0


def test_other_rule_steps_reverses_and_stops():
    staircase = whispy.Staircase(
        OTHER_LEVELS, build_screen=lambda level: {"test": [level]},
        **OTHER_RULE)
    results = drive(staircase, [row[0] for row in OTHER_TRACK])

    assert_track(results, OTHER_TRACK, OTHER_LEVELS)
    assert len(results) == 17
    assert staircase.reversal_levels() == [30, 50, 30]
    assert staircase.threshold() == pytest.approx(110 / 3)
    assert staircase.current_index == 3


def test_threshold_of_named_levels_is_the_mean_reversal_index():
    names = ["l0", "l1", "l2", "l3", "l4", "l5"]
    staircase = whispy.Staircase(
        names, build_screen=lambda level: {"test": [level]}, **OTHER_RULE)
    drive(staircase, [row[0] for row in OTHER_TRACK])

    assert staircase.reversal_levels() == ["l2", "l4", "l2"]
    assert staircase.threshold() == pytest.approx(8 / 3)


@pytest.mark.parametrize("make_levels", [
    list,
    np.array,                                     # int64
    lambda values: np.array(values, dtype=np.int32),
    lambda values: np.array(values, dtype=np.float32),
    lambda values: np.array(values, dtype=np.float64),
], ids=["list", "int64", "int32", "float32", "float64"])
def test_threshold_of_numeric_levels_is_the_mean_level(make_levels):
    staircase = whispy.Staircase(
        make_levels(OTHER_LEVELS), build_screen=lambda level: {"test": [level]},
        **OTHER_RULE)
    drive(staircase, [row[0] for row in OTHER_TRACK])

    threshold = staircase.threshold()
    assert type(threshold) is float
    assert threshold == pytest.approx(110 / 3)


@pytest.mark.parametrize("levels", [
    [False, True, False, True, False, True],
    np.array([False, True, False, True, False, True]),
], ids=["bool", "np.bool_"])
def test_threshold_of_boolean_levels_is_the_mean_reversal_index(levels):
    staircase = whispy.Staircase(
        levels, build_screen=lambda level: {"test": [level]}, **OTHER_RULE)
    drive(staircase, [row[0] for row in OTHER_TRACK])

    assert staircase.threshold() == pytest.approx(8 / 3)


def test_a_finished_staircase_takes_no_further_trial(staircase):
    drive(staircase, [row[0] for row in CONFIG_TRACK])

    with pytest.raises(RuntimeError, match="finished"):
        staircase.next_screen()
    with pytest.raises(RuntimeError, match="finished"):
        staircase.update(True)
    assert len(staircase.get_results()) == 18


def test_without_build_screen_update_records_each_trial_with_its_rt(
        monkeypatch):
    clock = iter([100.0, 101.5, 101.5, 104.0, 104.0])
    monkeypatch.setattr("whispy.staircase.time.time", lambda: next(clock))
    staircase = whispy.Staircase([1, 2, 3, 4])  # no build_screen

    staircase.update(True)  # 1.5 s after construction
    staircase.update(False)  # 2.5 s after the first update

    results = staircase.get_results()
    assert results["correct"].tolist() == [True, False]
    assert results["rt"].tolist() == pytest.approx([1.5, 2.5])


def test_next_screen_restarts_the_response_timer(monkeypatch):
    clock = iter([0.0, 10.0, 12.0, 12.0])
    monkeypatch.setattr("whispy.staircase.time.time", lambda: next(clock))
    staircase = whispy.Staircase(
        [1, 2, 3, 4], build_screen=lambda level: {"test": [level]})

    staircase.next_screen()  # shown 10 s after construction
    staircase.update(True)

    assert staircase.get_results()["rt"].tolist() == pytest.approx([2.0])


# ---------------------------------------------------------------- load time
@pytest.mark.parametrize("start_index", [-1, -6, 6])
def test_constructor_rejects_a_start_index_outside_the_levels(start_index):
    with pytest.raises(ValueError, match="start_index"):
        whispy.Staircase(OTHER_LEVELS, start_index=start_index)


def test_from_config_counts_a_negative_start_index_from_the_end(configs):
    path = str(configs / "staircase_n_afc.yml")

    easiest = whispy.Staircase.from_config(path)  # start_index: -1
    assert (easiest.current_index, easiest.current_level) == (10, 12)
    hardest = whispy.Staircase.from_config(path, start_index=-11)
    assert (hardest.current_index, hardest.current_level) == (0, 2)


@pytest.mark.parametrize("start_index", [-12, 11])
def test_from_config_rejects_a_start_index_outside_the_levels(
        configs, start_index):
    with pytest.raises(ValueError, match="start_index"):
        whispy.Staircase.from_config(
            str(configs / "staircase_n_afc.yml"), start_index=start_index)


def _config_with_levels(configs, levels):
    config = read_config(str(configs / "staircase_n_afc.yml"))
    return dict(config, trial=dict(config["trial"], levels=levels))


@pytest.mark.parametrize("levels", [[1, 2, 3, 4], [2, 3, "1"]])
def test_from_config_rejects_a_level_that_is_the_standard(configs, levels):
    # standard: 1; at that level every interval plays the same stimulus
    # and every button would count as correct
    config = _config_with_levels(configs, levels)
    with pytest.raises(ValueError, match=r"trial\.standard.*\b1\b"):
        whispy.Staircase.from_config(config)


def test_from_config_lets_a_custom_build_screen_use_the_standard(configs):
    config = _config_with_levels(configs, [1, 2, 3, 4])

    staircase = whispy.Staircase.from_config(
        config, start_index=0,
        build_screen=lambda level: {"test": [level, 99], "correct": level})

    assert staircase.next_screen()["test"] == [1, 99]
