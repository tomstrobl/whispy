"""check_experiment: every mistake in a config is found before the first window.

The mistakes below used to stop a session at a later screen, or to change it
without any message (a key that is ignored, a default instead of the value).
"""
import copy
import re
import subprocess
import sys

import pytest

import whispy
from whispy.ui import (
    ABX, NAFC, DragAndDropMUSHRA, ScaleTest, check_info_screen,
    check_participant_id, check_questionnaire)
from whispy.utils import read_config

# test -> its config and the folder with its demo sounds
CONFIG_OF = {
    "abx": ("abx.yml", "abx"),
    "mushra": ("drag_and_drop_mushra.yml", "mushra"),
    "scale_test": ("scale_testing.yml", "scale_testing"),
    "staircase": ("staircase_n_afc.yml", "staircase"),
}


@pytest.fixture
def check(configs):
    """Check the shipped config of a test after `edit` changed it."""
    def _check(test, edit=None, **others):
        name, stimuli = CONFIG_OF[test]
        cfg = read_config(configs / name)
        if edit is not None:
            edit(cfg)
        whispy.check_experiment(
            test, cfg, configs.parent / "examples" / "demo_stimuli" / stimuli,
            **others)
    return _check


def put(*path, value):
    """An edit that sets the entry at `path`, like `("ui", "fontsize")`."""
    def edit(cfg):
        for key in path[:-1]:
            cfg = cfg[key]
        cfg[path[-1]] = value
    return edit


def drop(*path):
    """An edit that removes the entry at `path`."""
    def edit(cfg):
        for key in path[:-1]:
            cfg = cfg[key]
        del cfg[path[-1]]
    return edit


def misspell_section(cfg):
    items = cfg["experiment"][0]["block"]
    items[1] = {"sektion": items[1]["section"]}


SECTION = ("experiment", 0, "block", 1, "section")

# test, what is changed, and words that the error must contain
MISTAKES = {
    # MUSHRA: attributes
    "undefined attribute": (
        "mushra", put(*SECTION, "attribute", value="diference"),
        ["block 1, section 1", "'diference'", "Did you mean `difference`?"]),
    **{f"attribute without {key}": (
        "mushra", drop("attributes", "difference", key),
        ["'difference'", f"`{key}` is missing"])
       for key in ("task", "description", "neutral_value", "values", "labels")},
    "labels shorter than values": (
        "mushra", put("attributes", "difference", "labels", value=["a", "b"]),
        ["`labels` has 2 entries", "`values` has 5"]),
    "values not from low to high": (
        "mushra", put("attributes", "difference", "values",
                      value=[0, .5, .25, .75, 1]), ["`values` must be a list"]),
    "neutral value outside the scale": (
        "mushra", put("attributes", "difference", "neutral_value", value=7),
        ["`neutral_value` must be a number from 0 to 1", "it is 7"]),
    "misspelled attribute key": (
        "mushra", put("attributes", "difference", "lables", value=["a"]),
        ["`lables`", "did you mean `labels`?"]),
    "no autoplay_reference": (
        "mushra", drop("ui", "autoplay_reference"),
        ["`ui: autoplay_reference` is missing"]),
    "no autoplay_delay": (
        "mushra", drop("ui", "autoplay_delay"),
        ["`ui: autoplay_delay` is missing"]),
    "broken block_message": (
        "mushra", put("ui", "block_message", value="Rate {atribute}"),
        ["`ui: block_message`", "{attribute}"]),
    "misspelled section": (
        "mushra", misspell_section,
        ["block 1: `sektion`", "did you mean `section`?"]),
    "a block without sections": (
        "mushra", put("experiment", 0, "block", value=[{"block_name": "x"}]),
        ["block 1: has no `- section:`"]),
    # scale testing
    "questions as a mapping": (
        "scale_test", put("questions", value={"_default": [{"id": "r"}]}),
        ["`questions:` must be a list", "`per_stimulus_questions:`"]),
    "questions for no stimulus": (
        "scale_test", put("per_stimulus_questions", value={
            "smoth_dark": [{"id": "r", "prompt": "R"}]}),
        ["`per_stimulus_questions: smoth_dark`",
         "did you mean `smooth_dark`?"]),
    "unknown interaction_method": (
        "scale_test", put("questions", 0, "interaction_method", value="slidr"),
        ["`interaction_method`", '"slider"', "'slidr'"]),
    "scale_range that is not whole": (
        "scale_test", put("questions", 0, "scale_range", value=[0, .5]),
        ["`scale_range` must be two whole numbers", "[0, 0.5]"]),
    "slider with two positions": (
        "scale_test", put("questions", value=[{
            "id": "r", "prompt": "R", "interaction_method": "slider",
            "scale_range": [0, 1]}]), ["only two positions", "[0, 100]"]),
    "repeated question id": (
        "scale_test", put("questions", value=[
            {"id": "r", "prompt": "R"}, {"id": "r", "prompt": "S"}]),
        ["its own `id`", "'r'"]),
    "no questions": (
        "scale_test", drop("questions"), ["`questions:` is missing"]),
    # the blocks of the other tests
    "an empty level": (
        "staircase", put("trial", "levels", 1, value=None),
        ["trial.levels", "empty item 2"]),
    "start_index outside the levels": (
        "staircase", put("staircase", "start_index", value=99),
        ["`staircase: start_index`", "it is 99"]),
    "misspelled staircase key": (
        "staircase", put("staircase", "n_dwn", value=2),
        ["`staircase: n_dwn`", "did you mean `n_down`?"]),
    "empty autoplay_gap": (
        "staircase", put("test", "autoplay_gap", value=None),
        ["`test: autoplay_gap` must be a number", "it is empty"]),
    "a quoted false": (
        "abx", put("test", "shuffle_ab", value="false"),
        ["`test: shuffle_ab` must be true or false", "'false'"]),
    "misspelled repetitions": (
        "abx", put("experiment", value={"repetition": 8}),
        ["`experiment: repetition`", "did you mean `repetitions`?"]),
    "a pair with an unknown key": (
        "abx", put("pairs", 0, "nme", value="x"),
        ["pairs, pair 1: `nme`", "did you mean `name`?"]),
    "a block of another test": (
        "abx", put("questions", value=[]), ["`questions` is not a key"]),
    "misspelled block": (
        "abx", put("experimnt", value={"seed": 1}),
        ["`experimnt`", "did you mean `experiment`?"]),
    "a key of a sound": (
        "abx", lambda cfg: next(iter(cfg["SoundDevice"].values())).update(gain=2),
        ["SoundDevice, ", "`gain`"]),
    **{f"empty task ({test})": (
        test, put("trial", "task", value=None), ["`trial: task`", "empty"])
       for test in ("abx", "scale_test", "staircase")},
    # the look
    "a size that is a word": (
        "abx", put("ui", "task_fontsize", value="big"),
        ["`ui: task_fontsize` must be a whole number", "'big'"]),
    "misspelled look key": (
        "abx", put("ui", "task_fontsze", value=20),
        ["`ui: task_fontsze`", "did you mean `task_fontsize`?"]),
    "a color that does not exist": (
        "abx", put("ui", "fontcolor", value="blak"),
        ["`ui: fontcolor` must be a color", "'blak'"]),
    "a share that is a word": (
        "staircase", put("ui", "content_top_share", value="high"),
        ["`ui: content_top_share` must be a number from 0 to 1"]),
    "a broken progress text": (
        "abx", put("ui", "progress_text", value="{curent} of {total}"),
        ["`ui: progress_text`", "{current}"]),
    "a ui key of another window": (
        "abx", put("ui", "autoplay_delay", value=1),
        ["`ui: autoplay_delay` has no effect here"]),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_a_mistake_is_found_before_the_first_window(check, name):
    test, edit, words = MISTAKES[name]
    with pytest.raises(ValueError) as error:
        check(test, edit)
    for word in words:
        assert word in str(error.value)


@pytest.mark.parametrize("test", CONFIG_OF)
def test_the_shipped_configs_pass(configs, capsys, test):
    name, stimuli = CONFIG_OF[test]
    whispy.check_experiment(
        test, configs / name,
        configs.parent / "examples" / "demo_stimuli" / stimuli,
        info_screens=[configs / "welcome.yml", configs / "thanks.yml"],
        participant_id=configs / "participant_id.yml",
        questionnaires=sorted((configs / "questionnaires").glob("*.yml")))
    report = capsys.readouterr().out
    # the user sees which files were checked
    for file in (name, "design.yml", "welcome.yml", "thanks.yml",
                 "participant_id.yml", "questionnaire_consent.yml"):
        assert file in report


@pytest.mark.parametrize("test", CONFIG_OF)
def test_the_osc_output_passes_too(check, test):
    check(test, put("output", value="osc"))


OSC = {"output": "osc", "OSCHandler": {
    "ip": "127.0.0.1", "port": 8000,
    "stimuli": {i: {"address": f"/{i}"} for i in ("a", "b", "c")}}}
SCHEDULE = [{"block": [{"section": {"test": ["a", "b"]}}]}]
MINIMAL = {
    "abx": {"trial": {"task": "Which?"}, "pairs": [{"a": "a", "b": "b"}]},
    "mushra": {
        "ui": {"autoplay_reference": False, "autoplay_delay": 0},
        "attributes": {"quality": {
            "task": "Rate", "description": "", "neutral_value": 0,
            "values": [0, 1], "labels": ["low", "high"]}},
        "experiment": [{"block": [{"section": {
            "attribute": "quality", "reference": "c", "test": ["a", "b"]}}]}]},
    "scale_test": {
        "trial": {"task": "Listen"}, "experiment": SCHEDULE,
        "questions": [{"id": "r", "prompt": "Rough?"}]},
    "staircase": {
        "trial": {"task": "Which?", "standard": "a", "levels": ["b", "c"]}},
}


@pytest.mark.parametrize("test", MINIMAL)
def test_a_minimal_config_passes_and_can_be_shown(stub_handler_cls, test):
    # everything that has a default can be left out
    cfg = {**copy.deepcopy(OSC), **copy.deepcopy(MINIMAL[test])}
    whispy.check_experiment(test, cfg)

    handler = stub_handler_cls(["a", "b", "c"])
    window, keyword, build = {
        "abx": (ABX, "abx_config", whispy.abx_screens),
        "mushra": (DragAndDropMUSHRA, "drag_and_drop_mushra",
                   whispy.mushra_screens),
        "scale_test": (ScaleTest, "scale_test_config",
                       whispy.scale_test_screens),
        "staircase": (NAFC, "n_afc_config",
                      lambda cfg: [whispy.staircase_screen(cfg, "b")]),
    }[test]
    for screen in build(cfg):
        shown = window(screen=screen, stimuli_handler=handler, blocking=False,
                       debug=True, **{keyword: cfg})
        shown.close()


@pytest.mark.parametrize("test", ["abx", "staircase"])
def test_an_empty_test_block_uses_the_defaults(check, configs, test,
                                               stub_handler_cls):
    check(test, put("test", value=None))
    cfg = read_config(configs / CONFIG_OF[test][0])
    cfg["test"] = None
    if test == "abx":
        screen, window, name = whispy.abx_screens(cfg)[0], ABX, "abx_config"
    else:
        level = cfg["trial"]["levels"][0]
        screen = whispy.staircase_screen(cfg, level)
        window, name = NAFC, "n_afc_config"
    shown = window(screen=screen, stimuli_handler=stub_handler_cls([]),
                   blocking=False, debug=True, **{name: cfg})
    shown.close()


def test_a_placeholder_without_a_value_in_the_ui_block_is_no_mistake(check):
    check("abx", put("ui", "task_fontsize", value=None))


def test_every_mistake_of_every_file_is_in_one_error(configs, tmp_path):
    files = {}
    for name, old, new in [
            ("abx.yml", "repetitions:", "repetition:"),
            ("welcome.yml", "message:", "mesage:"),
            ("thanks.yml", "message:", "massage:"),
            ("participant_id.yml", "  prompt:", "  promt:"),
            ("questionnaires/questionnaire_consent.yml",
             "type: single_choice", "type: singel_choice")]:
        text = (configs / name).read_text(encoding="utf-8")
        assert re.search(f"^ *(- )?{old.strip()}", text, re.MULTILINE), name
        files[name] = tmp_path / name.split("/")[-1]
        files[name].write_text(
            re.sub(f"(?m)^( *(?:- )?){old.strip()}", rf"\g<1>{new.strip()}",
                   text), encoding="utf-8")
    abx, welcome, thanks, participant_id, consent = files.values()

    with pytest.raises(ValueError) as error:
        whispy.check_experiment(
            "abx", abx, configs.parent / "examples" / "demo_stimuli" / "abx",
            info_screens=[welcome, thanks], participant_id=participant_id,
            questionnaires=[consent])
    message = str(error.value)
    for file, mistake in [
            (abx, "`experiment: repetition` is not a key"),
            (welcome, "`ui: message` is missing"),
            (thanks, "did you mean `message`?"),
            (participant_id, "did you mean `prompt`?"),
            (consent, "unsupported type 'singel_choice'")]:
        # the mistake stands below the name of its file
        assert mistake in message.split(f"{file}:\n")[1].split("\n\n")[0]


def test_a_mistake_in_design_yml_is_found(check, monkeypatch, tmp_path):
    from whispy import checks
    from whispy.utils import config_checks

    design = config_checks.read_config(config_checks.DESIGN_FILE)
    design["butto_size"] = 3
    design["button_color_active"] = None  # `#5cb874` without quotes
    monkeypatch.setattr(
        checks, "design_problems",
        lambda: config_checks.design_problems(design))
    with pytest.raises(ValueError, match="(?s)`butto_size`.*`button_size`"
                                         ".*`button_color_active` is empty"):
        check("abx")


def test_a_bad_sound_and_a_bad_key_are_in_one_error(check):
    def edit(cfg):
        cfg["pairs"][0]["a"] = "not there"
        cfg["ui"]["task_fontsize"] = "big"
    with pytest.raises(ValueError, match="(?s)task_fontsize.*not there"):
        check("abx", edit)


@pytest.mark.parametrize("text, words", [
    (None, "does not exist"),
    ("ui:\n\tmessage: x\n", "not valid YAML"),
    ("ui: {}\nui: {}\n", "ui"),
    ("- a\n- b\n", "must be a mapping"),
])
def test_a_file_that_cannot_be_read_is_reported(configs, tmp_path, text, words):
    file = tmp_path / "abx.yml"
    if text is not None:
        file.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=words) as error:
        whispy.check_experiment("abx", file, info_screens=file)
    # the config of the test and the info screen, each with its problem
    assert str(error.value).count(f"\n{file}:\n") == 2


def test_an_unknown_test_name_is_refused():
    with pytest.raises(ValueError, match="'mushr'.*'mushra'"):
        whispy.check_experiment("mushr", {})


def test_the_check_opens_no_window_and_starts_no_qt(configs):
    # a fresh Python, since other tests have made a QApplication already
    code = (
        "import sys, whispy\n"
        "from PyQt6.QtWidgets import QApplication\n"
        "whispy.check_experiment('abx', sys.argv[1] + '/abx.yml', sys.argv[2],"
        " info_screens=[sys.argv[1] + '/welcome.yml'],"
        " participant_id=sys.argv[1] + '/participant_id.yml')\n"
        "assert QApplication.instance() is None\n")
    stimuli = configs.parent / "examples" / "demo_stimuli" / "abx"
    subprocess.run([sys.executable, "-c", code, configs, stimuli], check=True,
                   cwd=configs.parent, capture_output=True)


# ---------------------------------------------- the check of one file alone
@pytest.mark.parametrize("ui, words", [
    ({"mesage": "Hi"}, "did you mean `message`"),
    ({"message": ""}, "must be a text that is not empty"),
    ({"message": "Hi", "fullscreen": "no"}, "fullscreen.*true or false"),
    (None, "must be a mapping"),
])
def test_check_info_screen_refuses_a_bad_config(ui, words):
    with pytest.raises(ValueError, match=words):
        check_info_screen({"ui": ui})


def test_check_info_screen_accepts_the_shipped_files(configs):
    check_info_screen(configs / "welcome.yml")
    check_info_screen(configs / "thanks.yml")


def test_the_checks_of_one_file_find_unknown_keys_too(configs):
    cfg = read_config(configs / "participant_id.yml")
    cfg["ui"]["seperator"] = "_"
    with pytest.raises(ValueError, match="did you mean `separator`"):
        check_participant_id(cfg)

    cfg = read_config(configs / "questionnaires" / "questionnaire.yml")
    cfg["questionnaire"][0]["questions"][0]["requird"] = True
    with pytest.raises(ValueError, match="did you mean `required`"):
        check_questionnaire(cfg)


# --------- the builders refuse a broken structure also without the check
@pytest.mark.parametrize("name", [
    "undefined attribute", "labels shorter than values",
    "a block without sections", "questions as a mapping",
    "questions for no stimulus", "unknown interaction_method",
    "scale_range that is not whole", "empty task (abx)",
    "empty task (scale_test)"])
def test_the_screen_builders_refuse_a_broken_structure(configs, name):
    test, edit, words = MISTAKES[name]
    cfg = read_config(configs / CONFIG_OF[test][0])
    edit(cfg)
    build = {"abx": whispy.abx_screens, "mushra": whispy.mushra_screens,
             "scale_test": whispy.scale_test_screens}[test]
    with pytest.raises(ValueError) as error:
        build(cfg)
    if not name.startswith("empty"):
        for word in words:
            assert word in str(error.value)


@pytest.mark.parametrize("path, value, words", [
    (("trial", "task"), None, "task"),
    (("trial", "levels", 1), None, "empty item 2"),
])
def test_the_staircase_refuses_an_empty_entry(configs, path, value, words):
    cfg = read_config(configs / "staircase_n_afc.yml")
    put(*path, value=value)(cfg)
    with pytest.raises(ValueError, match=words):
        staircase = whispy.Staircase.from_config(cfg)
        staircase.next_screen()


def test_a_block_without_a_name_is_called_by_its_number(configs):
    cfg = read_config(configs / "drag_and_drop_mushra.yml")
    named = cfg["experiment"][0]["block"][0]["block_name"]
    del cfg["experiment"][1]["block"][0]
    names = {screen["block"]: screen["block_name"]
             for screen in whispy.mushra_screens(cfg)}
    assert set(names.values()) == {named, "Block 2"}
