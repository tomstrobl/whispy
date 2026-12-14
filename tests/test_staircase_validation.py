"""Tests for the load-time checks of the Staircase and the default simulated listener (no GUI).

A wrong staircase config must fail when it is loaded, before a participant is
seated, and the dry run must use the listener its docstring describes.
"""
import types

import pytest

import whispy
import whispy.staircase


# --------------------------------------------------- constructor validation
@pytest.mark.parametrize("levels, kwargs, message", [
    ([], {}, "levels must contain"),
    ([1, 2, 3], {"n_up": 0}, "n_up and n_down"),
    ([1, 2, 3], {"n_down": 0}, "n_up and n_down"),
    ([1, 2, 3], {"step": 0}, "step must be"),
    ([1, 2, 3], {"step": -1}, "step must be"),
    ([1, 2, 3], {"big_step": 0}, "big_step must be"),
    ([1, 2, 3], {"reversals_for_big_step": -1}, "reversals_for_big_step must be"),
    ([1, 2, 3], {"max_reversals": 0}, "max_reversals and max_trials"),
    ([1, 2, 3], {"max_trials": 0}, "max_reversals and max_trials"),
    ([1, 2, 3], {"reversals_for_threshold": 0}, "reversals_for_threshold must be"),
])
def test_constructor_rejects_an_invalid_value(levels, kwargs, message):
    with pytest.raises(ValueError, match=message):
        whispy.Staircase(levels, **kwargs)


@pytest.mark.parametrize("kwargs", [
    {"n_up": 1, "n_down": 1},
    {"step": 1},
    {"big_step": None},
    {"big_step": 1},
    {"reversals_for_big_step": 0},
    {"max_reversals": 1, "max_trials": 1},
    {"reversals_for_threshold": 1},
])
def test_constructor_accepts_the_smallest_valid_value(kwargs):
    whispy.Staircase([1, 2, 3], **kwargs)


def test_constructor_accepts_a_single_level():
    staircase = whispy.Staircase(["only"])
    assert staircase.current_level == "only"


def test_from_config_rejects_an_invalid_value_of_the_staircase_block():
    cfg = {
        "test": {"n_choices": 3},
        "trial": {"task": "t", "standard": "ref", "levels": ["l1", "l2"]},
        "staircase": {"step": 0},
    }
    with pytest.raises(ValueError, match="step must be"):
        whispy.Staircase.from_config(cfg)


# ------------------------------------------------ default simulated listener
class _RecordingNumber:
    """Stands in for ``rng.random()``: records the probability it is compared with.

    ``rng.random() < p`` calls ``__lt__(p)``; the answer is always correct, so
    a staircase that starts at the easiest level walks down through every level.
    """

    def __init__(self, seen):
        self._seen = seen

    def __lt__(self, other):
        self._seen.append(other)
        return True


def _record_listener(monkeypatch, cfg):
    """Run ``simulate_staircase(cfg)`` and return ``{level: probability}`` it used."""
    seen = []

    class _Random:
        def __init__(self, seed=None):
            pass

        def random(self):
            return _RecordingNumber(seen)

    monkeypatch.setattr(
        whispy.staircase, "random", types.SimpleNamespace(Random=_Random))
    staircase = whispy.simulate_staircase(cfg)
    levels = list(staircase.get_results()["level"])
    assert len(levels) == len(seen)
    used = {}
    for level, probability in zip(levels, seen):
        used.setdefault(level, set()).add(probability)
    assert all(len(p) == 1 for p in used.values()), used
    return {level: p.pop() for level, p in used.items()}


def _listener_config(levels, n_choices=None):
    cfg = {
        "trial": {"task": "t", "standard": "ref", "levels": levels},
        "staircase": {"start_index": -1, "max_trials": 4 * len(levels),
                      "max_reversals": 99},
    }
    if n_choices is not None:
        cfg["test"] = {"n_choices": n_choices}
    return cfg


def test_default_listener_rises_from_just_above_chance_to_0_98(monkeypatch):
    levels = ["l1", "l2", "l3", "l4", "l5"]
    used = _record_listener(monkeypatch, _listener_config(levels, n_choices=2))
    # 1 / 2 + 0.05 = 0.55 at the hardest level, 0.98 at the easiest, equal steps
    expected = [0.55, 0.6575, 0.765, 0.8725, 0.98]
    assert list(used) == list(reversed(levels))   # every level was visited
    assert [used[level] for level in levels] == pytest.approx(expected)


def test_default_listener_reads_n_choices(monkeypatch):
    levels = ["l1", "l2", "l3"]
    used = _record_listener(monkeypatch, _listener_config(levels, n_choices=4))
    # 1 / 4 + 0.05 = 0.3 at the hardest level
    assert [used[level] for level in levels] == pytest.approx([0.3, 0.64, 0.98])


def test_default_listener_assumes_3_choices_without_a_test_block(monkeypatch):
    levels = ["l1", "l2"]
    used = _record_listener(monkeypatch, _listener_config(levels))
    assert [used[level] for level in levels] == pytest.approx([1 / 3 + 0.05, 0.98])


def test_default_listener_of_a_single_level_is_just_above_chance(monkeypatch):
    used = _record_listener(monkeypatch, _listener_config(["only"], n_choices=2))
    assert used == {"only": pytest.approx(0.55)}
