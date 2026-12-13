"""Tests for the Staircase run loop and its after_trial hook (no GUI)."""
import random

import pandas as pd
import pytest

import whispy
from whispy.utils import ResultsAutosaver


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
