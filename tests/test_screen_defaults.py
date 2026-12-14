"""The documented defaults of the screen builders, for configs that leave
the keys out.

A changed default moves every experiment whose config omits the key: an ABX
session in config order, an ABX order that differs per run, or a staircase
with 2 intervals instead of 3 (chance level 1/2 instead of 1/3).
"""
import pytest

from whispy import abx_screens, staircase_screen

N_PAIRS = 10


def abx_config(experiment="omitted"):
    """An ABX config with ten pairs; ``experiment`` is the block or left out."""
    cfg = {
        "trial": {"task": "Is X the same as A or B?"},
        "pairs": [{"a": f"a{i}", "b": f"b{i}", "name": f"pair {i}"}
                  for i in range(N_PAIRS)],
    }
    if experiment != "omitted":
        cfg["experiment"] = experiment
    return cfg


def pair_order(screens):
    return [screen["section_name"] for screen in screens]


CONFIG_ORDER = [f"pair {i}" for i in range(N_PAIRS)]

# The experiment block with neither `shuffle_trials` nor `seed`.
WITHOUT_KEYS = ["omitted", None, {}, {"repetitions": 1}]


@pytest.mark.parametrize("experiment", WITHOUT_KEYS)
def test_abx_trials_are_shuffled_by_default(experiment):
    screens = abx_screens(abx_config(experiment))
    assert sorted(pair_order(screens)) == CONFIG_ORDER
    assert pair_order(screens) != CONFIG_ORDER


@pytest.mark.parametrize("experiment", WITHOUT_KEYS)
def test_abx_default_order_is_the_same_for_every_call(experiment):
    assert abx_screens(abx_config(experiment)) == abx_screens(
        abx_config(experiment))


@pytest.mark.parametrize("experiment", WITHOUT_KEYS)
def test_abx_defaults_are_shuffle_with_seed_0(experiment):
    explicit = abx_config({"shuffle_trials": True, "seed": 0})
    assert abx_screens(abx_config(experiment)) == abx_screens(explicit)


def staircase_config(test="omitted"):
    """A staircase config; ``test`` is the `test:` block or left out."""
    cfg = {
        "trial": {"task": "Pick the odd one out.", "standard": "ref",
                  "levels": ["l1", "l2", "l3"]},
    }
    if test != "omitted":
        cfg["test"] = test
    return cfg


@pytest.mark.parametrize("test", ["omitted", None, {}, {"other_key": 1}])
def test_staircase_screen_has_3_intervals_by_default(test):
    screen = staircase_screen(staircase_config(test), "l2")
    assert screen["test"] == ["ref", "ref", "l2"]
    assert screen["correct"] == "l2"
