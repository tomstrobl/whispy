"""Tests for ExperimentScheduler: order, flags, progress and screen splitting.

The schedule decides which stimuli a results row belongs to, so the tests
build small inline ``experiment:`` blocks and check every screen.
"""
import copy
import time

import numpy as np
import pytest
import yaml

import whispy
from whispy.utils import read_config

# Two blocks. Block 0 has sections of 3 and 2 conditions; block 1 has a
# section of 8 conditions (more than one screen holds) and a section of 1.
EXPERIMENT = [
    {"block": [
        {"block_name": "Block A"},
        {"section": {"section_name": "A1", "attribute": "difference",
                     "reference": "ref_a", "test": [1, 2, 3]}},
        {"section": {"section_name": "A2", "attribute": "brightness",
                     "reference": "ref_a", "test": [4, 5]}},
    ]},
    {"block": [
        {"block_name": "Block B"},
        {"section": {"section_name": "B1", "attribute": "difference",
                     "reference": "ref_b",
                     "test": [10, 11, 12, 13, 14, 15, 16, 17]}},
        {"section": {"section_name": "B2", "test": [20]}},
    ]},
]

# What each (block, section) of EXPERIMENT holds.
SECTIONS = {
    (0, 0): ("Block A", "A1", "difference", "ref_a", [1, 2, 3]),
    (0, 1): ("Block A", "A2", "brightness", "ref_a", [4, 5]),
    (1, 0): ("Block B", "B1", "difference", "ref_b",
             [10, 11, 12, 13, 14, 15, 16, 17]),
    (1, 1): ("Block B", "B2", None, None, [20]),
}

FIXED = dict(randomize_blocks=False, randomize_sections=False,
             randomize_conditions=False)


def schedule(experiment=None, **kwargs):
    """The schedule as a list of screens with plain-list ``test`` values."""
    experiment = copy.deepcopy(EXPERIMENT if experiment is None else experiment)
    scheduler = whispy.ExperimentScheduler(experiment=experiment, **kwargs)
    return [{**screen, "test": [int(c) for c in screen["test"]]}
            for screen in scheduler]


def one_section(conditions):
    """An experiment of one block with one section of these conditions."""
    return [{"block": [{"block_name": "Only"},
                       {"section": {"section_name": "S",
                                    "test": list(conditions)}}]}]


def assert_schedule_is_consistent(screens):
    """Every rule a schedule of EXPERIMENT must obey, whatever its order."""
    total = len(screens)
    shown = {}
    order = []
    for position, screen in enumerate(screens, start=1):
        key = (screen["block"], screen["section"])
        name, section_name, attribute, reference, _ = SECTIONS[key]

        # the screen carries its own section's content
        assert screen["block_name"] == name
        assert screen["section_name"] == section_name
        assert screen["attribute"] == attribute
        assert screen["reference"] == reference
        assert 1 <= len(screen["test"]) <= 7
        shown.setdefault(key, []).extend(screen["test"])

        # the flags follow from the screen before
        previous = screens[position - 2] if position > 1 else None
        if previous is None:
            block_changed, section_changed = True, True
        else:
            block_changed = previous["block"] != screen["block"]
            section_changed = (not block_changed
                               and previous["section"] != screen["section"])
        assert screen["block_changed"] is block_changed, position
        assert screen["section_changed"] is section_changed, position

        assert screen["progress"] == {"current": position, "total": total}
        if not order or order[-1] != key:
            order.append(key)

    # each condition appears exactly once, in its own section
    assert set(shown) == set(SECTIONS)
    for key, conditions in shown.items():
        assert sorted(conditions) == SECTIONS[key][4]
    # a section is shown in one piece, and so is a block
    assert len(order) == len(set(order)) == len(SECTIONS)
    blocks = [key[0] for key in order]
    assert blocks in ([0, 0, 1, 1], [1, 1, 0, 0])
    return order


# ---------------------------------------------------------- fixed order
def test_fixed_order_gives_exactly_the_configured_schedule():
    screens = schedule(**FIXED)

    def screen(block, section, test, block_changed, section_changed, current):
        name, section_name, attribute, reference, _ = SECTIONS[block, section]
        return {
            "block": block, "section": section, "reference": reference,
            "test": test, "block_changed": block_changed,
            "section_changed": section_changed, "attribute": attribute,
            "block_name": name, "section_name": section_name,
            "progress": {"current": current, "total": 5}}

    assert screens == [
        screen(0, 0, [1, 2, 3], True, True, 1),
        screen(0, 1, [4, 5], False, True, 2),
        # a new block does not also count as a new section
        screen(1, 0, [10, 11, 12, 13, 14, 15, 16], True, False, 3),
        # the second screen of the same section: nothing changed
        screen(1, 0, [17], False, False, 4),
        screen(1, 1, [20], False, True, 5),
    ]
    assert_schedule_is_consistent(screens)


def test_flags_and_ids_are_plain_python_values():
    for screen in whispy.ExperimentScheduler(
            experiment=copy.deepcopy(EXPERIMENT), **FIXED):
        assert type(screen["block"]) is int
        assert type(screen["section"]) is int
        assert type(screen["block_changed"]) is bool
        assert type(screen["section_changed"]) is bool
        assert type(screen["test"]) is list  # no randomization: the YAML list


def test_the_scheduler_does_not_change_the_experiment_it_is_given():
    experiment = copy.deepcopy(EXPERIMENT)
    whispy.ExperimentScheduler(experiment=experiment, random_seed=3)
    assert experiment == EXPERIMENT


# ----------------------------------------------------------- randomization
@pytest.mark.parametrize("seed", range(25))
def test_a_randomized_schedule_shows_each_condition_exactly_once(seed):
    assert_schedule_is_consistent(schedule(random_seed=seed))


@pytest.mark.parametrize("seed", range(10))
def test_randomized_conditions_alone_keep_blocks_and_sections_in_order(seed):
    screens = schedule(randomize_blocks=False, randomize_sections=False,
                       randomize_conditions=True, random_seed=seed)
    order = assert_schedule_is_consistent(screens)
    assert order == [(0, 0), (0, 1), (1, 0), (1, 1)]


def test_the_same_seed_gives_the_same_schedule():
    assert schedule(random_seed=7) == schedule(random_seed=7)


def test_each_level_is_really_randomized():
    seeds = range(40)
    fixed = schedule(**FIXED)

    def orders(**randomize):
        return {str(schedule(**{**FIXED, **randomize}, random_seed=seed))
                for seed in seeds}

    def first_blocks(**randomize):
        return {schedule(**{**FIXED, **randomize}, random_seed=seed)[0]["block"]
                for seed in seeds}

    assert orders() == {str(fixed)}  # nothing randomized: the seed is unused
    assert first_blocks(randomize_blocks=True) == {0, 1}
    assert {schedule(**{**FIXED, "randomize_sections": True},
                     random_seed=seed)[0]["section"] for seed in seeds} == {0, 1}
    # 3 conditions have 6 orders; 40 seeds find more than one of them
    assert len({tuple(schedule(**{**FIXED, "randomize_conditions": True},
                               random_seed=seed)[0]["test"])
                for seed in seeds}) > 1


def test_a_section_of_2_conditions_is_shuffled_too():
    # every section of the shipped MUSHRA config has exactly 2 conditions
    orders = {tuple(schedule(one_section([1, 2]), randomize_conditions=True,
                             random_seed=seed)[0]["test"])
              for seed in range(20)}
    assert orders == {(1, 2), (2, 1)}


def test_an_unseeded_schedule_takes_its_seed_from_the_clock(monkeypatch):
    def unseeded_at(now):
        monkeypatch.setattr(time, "time", lambda: now)
        return schedule()

    # the same clock gives the same schedule, another clock another one
    assert unseeded_at(1000.0) == unseeded_at(1000.0)
    assert unseeded_at(1000.0) != unseeded_at(2000.0)


@pytest.mark.parametrize("conditions", [
    [2, 3, "anchor"], [1, 2, 0.5], ["a", "b", "c"], [1, 2, 3]])
@pytest.mark.parametrize("seed", range(5))
def test_a_shuffled_id_keeps_its_type(conditions, seed):
    test = whispy.ExperimentScheduler(
        experiment=one_section(conditions), random_seed=seed).schedule[0]["test"]

    assert type(test) is list
    assert sorted(map(repr, test)) == sorted(map(repr, conditions))


def test_a_seed_gives_the_order_that_a_shuffle_of_the_ids_gives():
    # the ids were shuffled directly once: a study with a fixed seed must
    # keep its order
    for conditions in ([1, 2, 3, 4, 5], ["ref", "a", "bb"]):
        for seed in range(20):
            rng = np.random.default_rng(seed)
            shuffled = [rng.permutation(conditions).tolist()
                        for _ in range(2)]
            experiment = one_section(conditions)
            experiment[0]["block"].append(experiment[0]["block"][1])
            screens = whispy.ExperimentScheduler(
                experiment=experiment, random_seed=seed,
                randomize_sections=False).schedule
            assert [list(screen["test"]) for screen in screens] == shuffled


def test_a_text_in_place_of_the_list_of_ids_is_refused():
    # not shuffled into its letters
    experiment = one_section([])
    experiment[0]["block"][1]["section"]["test"] = "anchor"
    with pytest.raises(ValueError, match="'S'.*must be a list.*'anchor'"):
        whispy.ExperimentScheduler(experiment=experiment, random_seed=1)


# ---------------------------------------------------------------- splitting
@pytest.mark.parametrize("randomize", [False, True])
def test_a_section_of_8_conditions_becomes_two_screens(randomize):
    screens = schedule(one_section(range(1, 9)), randomize_conditions=randomize,
                       random_seed=1)

    assert [len(screen["test"]) for screen in screens] == [7, 1]
    assert sorted(screens[0]["test"] + screens[1]["test"]) == list(range(1, 9))
    assert [screen["section"] for screen in screens] == [0, 0]
    assert [screen["block_changed"] for screen in screens] == [True, False]
    assert [screen["section_changed"] for screen in screens] == [True, False]
    assert [screen["progress"] for screen in screens] == [
        {"current": 1, "total": 2}, {"current": 2, "total": 2}]


@pytest.mark.parametrize("n_conditions, sizes", [
    (1, [1]), (7, [7]), (8, [7, 1]), (14, [7, 7]), (15, [7, 7, 1])])
def test_screens_hold_at_most_7_conditions_by_default(n_conditions, sizes):
    screens = schedule(one_section(range(n_conditions)), **FIXED)
    assert [len(screen["test"]) for screen in screens] == sizes
    assert sum((screen["test"] for screen in screens), []) == list(
        range(n_conditions))


def test_max_conditions_per_gui_sets_the_screen_size():
    screens = schedule(one_section(range(8)), max_conditions_per_gui=3,
                       **FIXED)
    assert [screen["test"] for screen in screens] == [
        [0, 1, 2], [3, 4, 5], [6, 7]]


# ------------------------------------------------------------------- input
def test_the_experiment_can_be_a_list_a_config_or_a_path(tmp_path):
    expected = schedule(**FIXED)
    config = {"ui": {}, "experiment": copy.deepcopy(EXPERIMENT)}
    path = tmp_path / "experiment.yml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")

    assert schedule(config, **FIXED) == expected
    assert schedule(str(path), **FIXED) == expected


def test_a_missing_experiment_fails_at_load_time():
    with pytest.raises(ValueError, match="needs an experiment"):
        whispy.ExperimentScheduler()
    with pytest.raises(ValueError, match="no `experiment:` block"):
        whispy.ExperimentScheduler(experiment={"ui": {}})


@pytest.mark.parametrize("name", ["drag_and_drop_mushra.yml",
                                  "scale_testing.yml"])
def test_the_shipped_configs_schedule_each_condition_exactly_once(
        configs, name):
    experiment = read_config(str(configs / name))["experiment"]
    expected = sorted(
        (b, s, str(condition))
        for b, block in enumerate(experiment)
        for s, section in enumerate(
            [entry for entry in block["block"] if "section" in entry])
        for condition in section["section"]["test"])

    for seed in range(5):
        screens = whispy.ExperimentScheduler(
            experiment=experiment, random_seed=seed).schedule
        shown = sorted(
            (screen["block"], screen["section"], str(condition))
            for screen in screens for condition in screen["test"])
        assert shown == expected
        assert [screen["progress"]["current"] for screen in screens] == list(
            range(1, len(screens) + 1))
