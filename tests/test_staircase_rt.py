"""The response time (``rt``) of the staircase trials.

``run_staircase`` saves the ``rt`` that the N-AFC window measured: from the
screen being shown to Submit, or, with ``test.autoplay``, from the end of the
automatic run-through (finished or interrupted) to Submit. The staircase's
own timer is the fallback when no ``rt`` is given.

The clock is simulated and only moves when a test moves it, and the timer of
the run-through is fired by hand, so nothing here waits.
"""
import copy

import pytest

import whispy
from whispy.ui import NAFC
from whispy.ui.base import _BaseUIWindow
from whispy.utils import read_config


class Clock:
    """Stands in for ``time.time``."""

    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


@pytest.fixture
def clock(monkeypatch):
    c = Clock()
    monkeypatch.setattr("time.time", c)
    return c


@pytest.fixture
def config(configs):
    return copy.deepcopy(read_config(str(configs / "staircase_n_afc.yml")))


@pytest.fixture
def handler(config, stub_handler_cls):
    return stub_handler_cls(list(config["SoundDevice"]))


def play_next_interval(window):
    """Let the timer of the run-through fire once."""
    assert window._autoplay_timer.isActive()
    window._autoplay_timer.stop()    # a single-shot timer that fires is off
    window._autoplay_timer.timeout.emit()


def finish_run_through(window, clock, seconds_per_interval=1.0):
    while window._autoplay_timer.isActive():
        play_next_interval(window)
        if window._autoplay_timer.isActive():
            clock.advance(seconds_per_interval)


def click(window, index):
    window._on_choice_clicked(
        window._choices[index], window._choice_buttons[index])


def click_every_interval(window):
    for index in range(len(window._choices)):
        click(window, index)


# ------------------------------------------------------------- the window
@pytest.fixture
def autoplay_window(clock, config, handler, nafc_screen):
    config["test"]["autoplay"] = True
    window = NAFC(screen=nafc_screen, stimuli_handler=handler,
                  n_afc_config=config, blocking=False)
    yield window
    window.unblock()


def test_window_rt_starts_when_the_run_through_has_finished(
        autoplay_window, clock):
    finish_run_through(autoplay_window, clock)
    clock.advance(0.5)
    click(autoplay_window, 0)    # the run-through counts as the first listen
    clock.advance(0.25)
    autoplay_window._on_submit_clicked()
    assert autoplay_window.get_results()["rt"].iloc[0] == pytest.approx(0.75)


@pytest.mark.parametrize("intervals_played", [0, 1, 3])
def test_window_rt_starts_when_the_run_through_is_interrupted(
        autoplay_window, clock, intervals_played):
    for _ in range(intervals_played):
        play_next_interval(autoplay_window)
        clock.advance(0.9)
    clock.advance(0.05)
    click(autoplay_window, 0)    # the interruption: rt counts from here
    assert not autoplay_window._autoplay_timer.isActive()
    clock.advance(2.0)
    click_every_interval(autoplay_window)    # later clicks do not move it
    clock.advance(0.5)
    autoplay_window._on_submit_clicked()
    assert autoplay_window.get_results()["rt"].iloc[0] == pytest.approx(2.5)


def test_window_rt_without_autoplay_starts_with_the_screen(
        clock, config, handler, nafc_screen):
    config["test"]["autoplay"] = False
    window = NAFC(screen=nafc_screen, stimuli_handler=handler,
                  n_afc_config=config, blocking=False)
    clock.advance(3.0)
    click_every_interval(window)
    clock.advance(1.5)
    window._on_submit_clicked()
    assert window.get_results()["rt"].iloc[0] == pytest.approx(4.5)


# ------------------------------------------------------- run_staircase
def run_with_answer_times(monkeypatch, clock, config, handler, times):
    """Run one trial per entry of ``times``: the seconds before the answer."""
    remaining = iter(times)
    shown = []

    def answer(window):
        shown.append(window)
        finish_run_through(window, clock)
        clock.advance(next(remaining))
        click_every_interval(window)
        window._on_submit_clicked()

    monkeypatch.setattr(_BaseUIWindow, "wait_until_closed", answer)
    staircase = whispy.Staircase.from_config(config, max_trials=len(times))
    saved = []
    results = whispy.run_staircase(
        staircase, handler, config, after_trial=saved.append)
    assert len(shown) == len(times)
    return results, saved


@pytest.mark.parametrize("autoplay", [False, True])
def test_run_staircase_saves_the_rt_of_the_window(
        monkeypatch, clock, config, handler, autoplay):
    config["test"]["autoplay"] = autoplay
    times = [0.5, 2.0, 1.25]
    results, saved = run_with_answer_times(
        monkeypatch, clock, config, handler, times)
    assert results["rt"].tolist() == pytest.approx(times)
    # also in what the autosaver gets after each trial
    assert [df["rt"].iloc[-1] for df in saved] == pytest.approx(times)


def test_run_staircase_times_a_custom_run_trial_itself(
        clock, config, handler):
    times = iter([0.5, 2.0])
    answers = iter([True, False])

    def my_trial(screen, parent):
        clock.advance(next(times))
        return next(answers)

    staircase = whispy.Staircase.from_config(config, max_trials=2)
    results = whispy.run_staircase(
        staircase, handler, config, run_trial=my_trial)
    assert results["correct"].tolist() == [True, False]
    assert results["rt"].tolist() == pytest.approx([0.5, 2.0])


# ------------------------------------------------------- the staircase
def make_staircase(**kwargs):
    return whispy.Staircase(
        [1, 2, 3, 4], build_screen=lambda level: {"test": [level]}, **kwargs)


def test_run_takes_the_rt_that_run_trial_returns(clock):
    answers = iter([(True, 0.5), (False, None), False, (True, 0.0)])

    def run_trial(screen):
        clock.advance(3.0)
        return next(answers)

    results = make_staircase(max_trials=4).run(run_trial)
    assert results["correct"].tolist() == [True, False, False, True]
    # without an rt (`None` or a plain bool) the own timer counts
    assert results["rt"].tolist() == pytest.approx([0.5, 3.0, 3.0, 0.0])


def test_update_takes_an_rt_and_falls_back_to_the_own_timer(clock):
    staircase = make_staircase()
    staircase.next_screen()
    clock.advance(4.0)
    staircase.update(True, rt=1.5)
    staircase.next_screen()
    clock.advance(2.0)
    staircase.update(True)
    assert staircase.get_results()["rt"].tolist() == pytest.approx([1.5, 2.0])
