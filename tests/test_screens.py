"""Tests for the screen builders and Staircase.from_config (no GUI)."""
import copy

import pytest

import whispy
from whispy import (
    abx_screens, mushra_screens, scale_test_screens, staircase_screen)
from whispy.ui import ABX, NAFC, DragAndDropMUSHRA, ScaleTest
from whispy.utils import read_config

SCREEN_META = {"block", "section", "trial_id", "block_name", "section_name"}


# ----------------------------------------------------------------------- ABX
def abx_config(**experiment):
    return {
        "trial": {"task": "Is X the same as A or B?"},
        "pairs": [
            {"a": "a1", "b": "b1", "name": "first"},
            {"a": "a2", "b": "b2"},
        ],
        "experiment": experiment,
    }


def test_abx_every_pair_appears_repetitions_times():
    screens = abx_screens(abx_config(repetitions=5, seed=3))
    assert len(screens) == 10
    pairs = [(s["a"], s["b"]) for s in screens]
    assert pairs.count(("a1", "b1")) == 5
    assert pairs.count(("a2", "b2")) == 5


def test_abx_screen_has_the_keys_the_window_needs():
    screens = abx_screens(abx_config(repetitions=2))
    for index, screen in enumerate(screens, start=1):
        assert set(screen) == {"a", "b", "x", "task", "progress"} | SCREEN_META
        assert screen["x"] in (screen["a"], screen["b"])
        assert screen["task"] == "Is X the same as A or B?"
        assert screen["trial_id"] == index
        assert screen["progress"] == {"current": index, "total": 4}
        assert (screen["block"], screen["section"]) == (0, 0)
        assert screen["block_name"] == "ABX"


def test_abx_section_name_is_the_pair_name_with_a_default():
    screens = abx_screens(abx_config(shuffle_trials=False))
    assert [s["section_name"] for s in screens] == ["first", "pair"]


def test_abx_block_name_comes_from_the_trial_block():
    cfg = abx_config()
    cfg["trial"]["block_name"] = "my block"
    assert {s["block_name"] for s in abx_screens(cfg)} == {"my block"}


def test_abx_same_seed_gives_the_same_list():
    cfg = abx_config(repetitions=8, seed=11)
    assert abx_screens(cfg) == abx_screens(cfg)


def test_abx_different_seeds_give_different_lists():
    first = abx_screens(abx_config(repetitions=8, seed=1))
    second = abx_screens(abx_config(repetitions=8, seed=2))
    assert first != second


def test_abx_without_shuffle_keeps_the_order_of_the_config():
    screens = abx_screens(abx_config(repetitions=3, shuffle_trials=False))
    assert [s["a"] for s in screens] == ["a1"] * 3 + ["a2"] * 3


def test_abx_shuffle_changes_the_order_but_not_the_content():
    plain = abx_screens(abx_config(repetitions=8, shuffle_trials=False))
    shuffled = abx_screens(abx_config(repetitions=8, shuffle_trials=True))
    assert [s["a"] for s in plain] != [s["a"] for s in shuffled]
    assert sorted(s["a"] for s in plain) == sorted(s["a"] for s in shuffled)
    assert [s["trial_id"] for s in shuffled] == list(range(1, 17))


def test_abx_x_is_drawn_from_both_stimuli():
    screens = abx_screens(abx_config(repetitions=40, seed=0))
    copies_of_a = sum(s["x"] == s["a"] for s in screens)
    assert 0 < copies_of_a < len(screens)


def test_abx_experiment_block_is_optional():
    cfg = abx_config()
    del cfg["experiment"]
    assert len(abx_screens(cfg)) == 2


def test_abx_does_not_change_the_config():
    cfg = abx_config(repetitions=2)
    before = copy.deepcopy(cfg)
    abx_screens(cfg)
    assert cfg == before


@pytest.mark.parametrize("change, message", [
    (lambda c: c.pop("pairs"), "pairs"),
    (lambda c: c.update(pairs=[]), "pairs"),
    (lambda c: c.update(pairs=[{"a": "a1"}]), "Pair 1"),
    (lambda c: c.update(pairs=["a1"]), "Pair 1"),
    (lambda c: c["pairs"][1].update(a=None), "Pair 2 .* empty `a:`"),
    (lambda c: c["pairs"][0].update(b=None), "Pair 1 .* empty `b:`"),
    (lambda c: c.pop("trial"), "trial"),
    (lambda c: c.update(trial={}), "trial.task"),
    (lambda c: c.update(experiment={"repetitions": 0}), "repetitions"),
    (lambda c: c.update(experiment=[1]), "experiment"),
])
def test_abx_bad_config_fails_with_a_clear_error(change, message):
    cfg = abx_config()
    change(cfg)
    with pytest.raises(ValueError, match=message):
        abx_screens(cfg)


def test_abx_shipped_config(configs):
    path = str(configs / "abx.yml")
    cfg = read_config(path)
    screens = abx_screens(path)
    assert len(screens) == len(cfg["pairs"]) * cfg["experiment"]["repetitions"]
    assert screens == abx_screens(cfg)
    defined = set(cfg["SoundDevice"])
    for screen in screens:
        assert {screen["a"], screen["b"], screen["x"]} <= defined


def test_abx_window_accepts_a_built_screen(pump, configs, stub_handler_cls):
    path = str(configs / "abx.yml")
    screen = abx_screens(path)[0]
    handler = stub_handler_cls(list(read_config(path)["SoundDevice"]))
    abx = ABX(screen=screen, stimuli_handler=handler, abx_config=path,
              blocking=False, debug=True)
    pump()
    for label in ("A", "B", "X"):
        abx._on_play_clicked(label)
    abx._on_answer_clicked("A")
    abx._on_submit_clicked()
    pump()
    row = abx.get_results().iloc[0]
    abx.close()
    assert row["x"] == screen["x"]
    assert row["trial_id"] == 1
    assert row["section_name"] == screen["section_name"]


# ------------------------------------------------------------- scale testing
def scale_config(**extra):
    cfg = {
        "trial": {"task": "Rate the sound."},
        "questions": [{"id": "global", "prompt": "Global?"}],
        "experiment": [
            {"block": [
                {"block_name": "one"},
                {"section": {"section_name": "s1", "test": ["a", "b", "c"]}},
                {"section": {"section_name": "s2", "test": ["d"]}},
            ]},
            {"block": [
                {"block_name": "two"},
                {"section": {"section_name": "s3", "test": ["e", "f"]}},
            ]},
        ],
    }
    cfg.update(extra)
    return cfg


def test_scale_one_screen_per_stimulus_and_each_stimulus_once():
    screens = scale_test_screens(scale_config())
    assert sorted(s["stimulus"] for s in screens) == list("abcdef")


def test_scale_screen_keys_trial_ids_and_progress():
    screens = scale_test_screens(scale_config())
    for index, screen in enumerate(screens, start=1):
        assert set(screen) == {"stimulus", "task", "progress"} | SCREEN_META
        assert screen["task"] == "Rate the sound."
        assert screen["trial_id"] == index
        assert screen["progress"] == {"current": index, "total": 6}


def test_scale_stimulus_keeps_the_names_of_its_block_and_section():
    home = {"a": ("one", "s1"), "b": ("one", "s1"), "c": ("one", "s1"),
            "d": ("one", "s2"), "e": ("two", "s3"), "f": ("two", "s3")}
    for screen in scale_test_screens(scale_config()):
        assert (screen["block_name"], screen["section_name"]) \
            == home[screen["stimulus"]]


def test_scale_stimuli_of_one_section_stay_together():
    screens = scale_test_screens(scale_config())
    sections = [s["section_name"] for s in screens]
    runs = [name for i, name in enumerate(sections)
            if i == 0 or sections[i - 1] != name]
    assert sorted(runs) == ["s1", "s2", "s3"]


def test_scale_order_of_the_config_without_randomization():
    screens = scale_test_screens(
        scale_config(), randomize_blocks=False, randomize_sections=False,
        randomize_conditions=False)
    assert [s["stimulus"] for s in screens] == list("abcdef")


def test_scale_seed_makes_the_order_reproducible():
    first = scale_test_screens(scale_config(), random_seed=5)
    assert first == scale_test_screens(scale_config(), random_seed=5)


def test_scale_stimulus_ids_are_plain_python_values():
    cfg = scale_config()
    cfg["experiment"][0]["block"][1]["section"]["test"] = [1, 2, 3]
    for screen in scale_test_screens(cfg):
        assert type(screen["stimulus"]) in (str, int)


def test_scale_no_questions_key_without_per_stimulus_questions():
    assert all("questions" not in s for s in scale_test_screens(scale_config()))


def test_scale_per_stimulus_questions_with_fallback_to_the_global_list():
    own = [{"id": "own", "prompt": "Own?"}]
    cfg = scale_config(per_stimulus_questions={"b": own})
    for screen in scale_test_screens(cfg):
        expected = own if screen["stimulus"] == "b" else cfg["questions"]
        assert screen["questions"] == expected


def test_scale_per_stimulus_questions_for_a_numeric_id():
    own = [{"id": "own", "prompt": "Own?"}]
    cfg = scale_config(per_stimulus_questions={2: own})
    cfg["experiment"] = [{"block": [
        {"block_name": "n"},
        {"section": {"section_name": "s", "test": [1, 2, 3]}}]}]
    by_id = {s["stimulus"]: s["questions"] for s in scale_test_screens(cfg)}
    assert by_id == {1: cfg["questions"], 2: own, 3: cfg["questions"]}


@pytest.mark.parametrize("change, message", [
    (lambda c: c.pop("trial"), "trial"),
    (lambda c: c.update(trial={}), "trial.task"),
    (lambda c: c.pop("experiment"), "experiment"),
])
def test_scale_bad_config_fails_with_a_clear_error(change, message):
    cfg = scale_config()
    change(cfg)
    with pytest.raises(ValueError, match=message):
        scale_test_screens(cfg)


def test_scale_shipped_config(configs):
    path = str(configs / "scale_testing.yml")
    cfg = read_config(path)
    screens = scale_test_screens(path)
    assert sorted(s["stimulus"] for s in screens) == sorted(cfg["SoundDevice"])


def test_scale_window_accepts_a_built_screen(pump, configs, stub_handler_cls):
    path = str(configs / "scale_testing.yml")
    screen = scale_test_screens(path)[0]
    handler = stub_handler_cls(list(read_config(path)["SoundDevice"]))
    window = ScaleTest(screen=screen, stimuli_handler=handler,
                       scale_test_config=path, blocking=False, debug=True)
    pump()
    assert window.screen["stimulus"] == screen["stimulus"]
    window.close()


# -------------------------------------------------------------------- MUSHRA
def mushra_config(n_conditions=3):
    return {"experiment": [
        {"block": [
            {"block_name": "quality"},
            {"section": {"section_name": "s1", "attribute": "quality",
                         "reference": 1,
                         "test": list(range(2, 2 + n_conditions))}},
            {"section": {"section_name": "s2", "attribute": "quality",
                         "reference": "ref", "test": ["a", "b"]}},
        ]},
        {"block": [
            {"block_name": "colour"},
            {"section": {"section_name": "s3", "attribute": "colour",
                         "test": ["c"]}},
        ]},
    ]}


def test_mushra_returns_the_screens_of_the_scheduler():
    cfg = mushra_config()
    screens = mushra_screens(cfg, random_seed=4)
    scheduled = list(whispy.ExperimentScheduler(
        experiment=cfg["experiment"], random_seed=4))
    assert isinstance(screens, list)
    assert len(screens) == len(scheduled) == 3
    for screen, original in zip(screens, scheduled):
        assert set(screen) == set(original)
        assert screen["test"] == list(original["test"])
        for key in set(original) - {"test"}:
            assert screen[key] == original[key]


def test_mushra_every_condition_appears_once_with_its_section():
    home = {"s1": ([2, 3, 4], 1, "quality"), "s2": (["a", "b"], "ref", "quality"),
            "s3": (["c"], None, "colour")}
    screens = mushra_screens(mushra_config())
    assert sorted(s["section_name"] for s in screens) == ["s1", "s2", "s3"]
    for screen in screens:
        test, reference, attribute = home[screen["section_name"]]
        assert sorted(screen["test"]) == test
        assert screen["reference"] == reference
        assert screen["attribute"] == attribute


def test_mushra_stimulus_ids_are_plain_python_values():
    for screen in mushra_screens(mushra_config()):
        assert type(screen["test"]) is list
        assert all(type(t) in (int, str) for t in screen["test"])
        assert type(screen["reference"]) in (int, str, type(None))


def test_mushra_progress_counts_the_screens():
    screens = mushra_screens(mushra_config())
    assert [s["progress"] for s in screens] == [
        {"current": i, "total": 3} for i in (1, 2, 3)]


def test_mushra_order_of_the_config_without_randomization():
    screens = mushra_screens(
        mushra_config(), randomize_blocks=False, randomize_sections=False,
        randomize_conditions=False)
    assert [s["test"] for s in screens] == [[2, 3, 4], ["a", "b"], ["c"]]
    assert [s["block_changed"] for s in screens] == [True, False, True]


def test_mushra_seed_makes_the_order_reproducible():
    cfg = mushra_config()
    assert mushra_screens(cfg, random_seed=9) == mushra_screens(cfg, random_seed=9)


def test_mushra_a_long_section_is_split_into_several_screens():
    screens = mushra_screens(
        mushra_config(n_conditions=8), randomize_blocks=False,
        randomize_sections=False)
    first, second = screens[0], screens[1]
    assert (len(first["test"]), len(second["test"])) == (7, 1)
    assert sorted(first["test"] + second["test"]) == list(range(2, 10))
    assert first["section_name"] == second["section_name"] == "s1"


@pytest.mark.parametrize("config", [{}, {"experiment": []}, []])
def test_mushra_missing_experiment_fails_with_a_clear_error(config):
    with pytest.raises(ValueError, match="experiment"):
        mushra_screens(config)


def test_mushra_shipped_config(configs):
    path = str(configs / "drag_and_drop_mushra.yml")
    cfg = read_config(path)
    defined = set(cfg["SoundDevice"])
    screens = mushra_screens(path)
    assert screens
    for screen in screens:
        assert set(screen["test"]) <= defined
        assert screen["reference"] is None or screen["reference"] in defined


def test_mushra_window_accepts_a_built_screen(pump, configs, stub_handler_cls):
    path = str(configs / "drag_and_drop_mushra.yml")
    cfg = read_config(path)
    screen = mushra_screens(cfg)[0]
    handler = stub_handler_cls(list(cfg["SoundDevice"]))
    mushra = DragAndDropMUSHRA(screen=screen, stimuli_handler=handler,
                               drag_and_drop_mushra=cfg, blocking=False,
                               debug=True)
    pump()
    mushra._on_continue_clicked()  # debug=True bypasses the listen-to-all rule
    pump()
    results = mushra.get_results(None)
    mushra.close()
    assert sorted(results["test"]) == sorted(screen["test"])
    assert len(results) == len(screen["test"])


# ----------------------------------------------------------------- staircase
def staircase_config(**rule):
    return {
        "test": {"n_choices": 3},
        "trial": {"task": "Pick the odd one out.", "standard": "ref",
                  "levels": ["l1", "l2", "l3", "l4"]},
        "staircase": rule,
    }


def test_staircase_screen_is_an_odd_one_out():
    screen = staircase_screen(staircase_config(), "l2")
    assert screen == {
        "test": ["ref", "ref", "l2"], "correct": "l2",
        "task": "Pick the odd one out.", "block": 0, "section": 0,
        "block_name": "Staircase", "section_name": "N-AFC"}


@pytest.mark.parametrize("n_choices", [2, 4, 5])
def test_staircase_screen_has_n_choices_intervals(n_choices):
    cfg = staircase_config()
    cfg["test"]["n_choices"] = n_choices
    screen = staircase_screen(cfg, "l1")
    assert len(screen["test"]) == n_choices
    assert screen["test"].count("ref") == n_choices - 1
    assert screen["test"].count("l1") == 1


def test_staircase_screen_names_come_from_the_trial_block():
    cfg = staircase_config()
    cfg["trial"].update(block_name="B", section_name="S")
    screen = staircase_screen(cfg, "l1")
    assert (screen["block_name"], screen["section_name"]) == ("B", "S")


@pytest.mark.parametrize("change, message", [
    (lambda c: c.pop("trial"), "trial"),
    (lambda c: c["trial"].pop("standard"), "trial.standard"),
    (lambda c: c["trial"].update(standard=None), "trial.standard.* empty"),
    (lambda c: c["trial"].pop("task"), "trial.task"),
    (lambda c: c["test"].update(n_choices=1), "n_choices"),
])
def test_staircase_screen_bad_config_fails_with_a_clear_error(change, message):
    cfg = staircase_config()
    change(cfg)
    with pytest.raises(ValueError, match=message):
        staircase_screen(cfg, "l1")


def test_from_config_reads_levels_and_rule():
    staircase = whispy.Staircase.from_config(
        staircase_config(n_up=1, n_down=3, start_index=2, max_trials=5))
    assert staircase.current_level == "l3"
    for _ in range(3):
        assert staircase.current_index == 2
        staircase.next_screen()
        staircase.update(True)
    assert staircase.current_index == 1      # 3 correct in a row: one step down
    while not staircase.finished:
        staircase.next_screen()
        staircase.update(True)
    assert len(staircase.get_results()) == 5     # max_trials


@pytest.mark.parametrize("start_index, level", [
    (-1, "l4"), (-2, "l3"), (-4, "l1"), (0, "l1"), (3, "l4")])
def test_from_config_negative_start_index_counts_from_the_end(start_index,
                                                              level):
    staircase = whispy.Staircase.from_config(
        staircase_config(start_index=start_index))
    assert staircase.current_level == level


@pytest.mark.parametrize("start_index", [-5, 4])
def test_from_config_rejects_a_start_index_outside_the_levels(start_index):
    with pytest.raises(ValueError, match="start_index"):
        whispy.Staircase.from_config(staircase_config(start_index=start_index))


def test_plain_constructor_still_rejects_a_negative_start_index():
    with pytest.raises(ValueError, match="start_index"):
        whispy.Staircase(["l1", "l2"], start_index=-1)


def test_from_config_default_screen_and_progress():
    staircase = whispy.Staircase.from_config(
        staircase_config(start_index=-1, max_trials=12))
    screen = staircase.next_screen()
    assert screen["test"] == ["ref", "ref", "l4"]
    assert screen["correct"] == "l4"
    assert screen["progress"] == {"current": 1, "total": 12}


def test_from_config_overrides_replace_config_values():
    staircase = whispy.Staircase.from_config(
        staircase_config(start_index=0, max_trials=50),
        start_index=-1, max_trials=2)
    assert staircase.current_level == "l4"
    assert len(staircase.run(lambda screen: True)) == 2


def test_from_config_takes_a_custom_build_screen():
    staircase = whispy.Staircase.from_config(
        staircase_config(), build_screen=lambda level: {"mine": level})
    assert staircase.next_screen()["mine"] == "l1"


def test_from_config_staircase_block_is_optional():
    cfg = staircase_config()
    del cfg["staircase"]
    assert whispy.Staircase.from_config(cfg).current_level == "l1"


@pytest.mark.parametrize("change, message", [
    (lambda c: c["trial"].pop("levels"), "trial.levels"),
    (lambda c: c["trial"].update(levels=[]), "trial.levels"),
    (lambda c: c.pop("trial"), "trial.levels"),
    (lambda c: c["trial"].pop("standard"), "trial.standard"),
    (lambda c: c["trial"].update(standard=None), "trial.standard.* empty"),
    (lambda c: c.update(staircase={"n_upp": 1}), "n_upp"),
    (lambda c: c.update(staircase=[1]), "staircase"),
    (lambda c: c.update(staircase={"n_down": 0}), "n_down"),
])
def test_from_config_bad_config_fails_at_load_time(change, message):
    cfg = staircase_config()
    change(cfg)
    with pytest.raises(ValueError, match=message):
        whispy.Staircase.from_config(cfg)


def test_from_config_shipped_config(configs):
    path = str(configs / "staircase_n_afc.yml")
    cfg = read_config(path)
    staircase = whispy.Staircase.from_config(path)
    assert staircase.current_level == cfg["trial"]["levels"][-1]
    screen = staircase.next_screen()
    assert len(screen["test"]) == cfg["test"]["n_choices"]
    assert screen["test"].count(cfg["trial"]["standard"]) \
        == cfg["test"]["n_choices"] - 1


def test_nafc_window_accepts_a_built_screen(pump, configs, stub_handler_cls):
    path = str(configs / "staircase_n_afc.yml")
    cfg = read_config(path)
    screen = whispy.Staircase.from_config(path).next_screen()
    handler = stub_handler_cls(list(cfg["SoundDevice"]))
    nafc = NAFC(screen=screen, stimuli_handler=handler, n_afc_config=path,
                blocking=False, debug=True)
    pump()
    assert len(nafc._choice_buttons) == cfg["test"]["n_choices"]
    nafc.close()


def test_mixed_ids_find_their_own_questions_when_shuffled():
    cfg = {"experiment": [{"block": [
               {"block_name": "B"},
               {"section": {"section_name": "S", "test": [2, 3, "anchor"]}}]}],
           "trial": {"task": "Rate."},
           "questions": [{"id": "common"}],
           "per_stimulus_questions": {
               2: [{"id": "q2"}], 3: [{"id": "q3"}],
               "anchor": [{"id": "q_anchor"}]}}
    screens = whispy.scale_test_screens(cfg, random_seed=1)
    assert {screen["stimulus"]: screen["questions"][0]["id"]
            for screen in screens} == {2: "q2", 3: "q3", "anchor": "q_anchor"}
