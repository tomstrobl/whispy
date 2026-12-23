"""Tests for read_config and load_design: what a researcher's YAML becomes."""
import copy
from pathlib import Path

import pytest
import yaml

from whispy.utils import load_design, read_config


@pytest.fixture
def design(configs):
    """The shipped design file, read directly."""
    with open(configs / "design.yml", encoding="utf-8") as file:
        return yaml.safe_load(file)


# ------------------------------------------------------------- read_config
def test_read_config_reads_a_yaml_file_from_a_str_or_a_path(tmp_path):
    path = tmp_path / "config.yml"
    path.write_text("output: osc\nlevels: [1, 2]\n", encoding="utf-8")
    expected = {"output": "osc", "levels": [1, 2]}

    assert read_config(str(path)) == expected
    assert read_config(path) == expected


def test_read_config_returns_a_loaded_config_unchanged():
    as_dict, as_list = {"a": 1}, [{"block": []}]
    assert read_config(as_dict) is as_dict
    assert read_config(as_list) is as_list


def test_read_config_reads_utf8_whatever_the_locale_says(tmp_path, monkeypatch):
    path = tmp_path / "config.yml"
    path.write_bytes('hint: "ℹ️ Größe – 5 µs"\n'.encode("utf-8"))
    # what Windows does: a file opened without an encoding is cp1252
    real_open = open

    def windows_open(file, mode="r", *args, encoding=None, **kwargs):
        if "b" not in mode and encoding is None:
            encoding = "cp1252"
        return real_open(file, mode, *args, encoding=encoding, **kwargs)

    monkeypatch.setattr("builtins.open", windows_open)
    assert read_config(str(path)) == {"hint": "ℹ️ Größe – 5 µs"}


def test_every_shipped_config_loads_as_a_mapping(configs):
    paths = sorted(Path(configs).rglob("*.yml"))
    assert len(paths) >= 8
    for path in paths:
        assert isinstance(read_config(str(path)), dict), path.name


def test_every_shipped_config_loads_to_what_plain_yaml_gives(configs):
    # the duplicate-key check refuses, it never changes what a file means
    for path in sorted(Path(configs).rglob("*.yml")):
        with open(path, encoding="utf-8") as file:
            assert read_config(path) == yaml.safe_load(file), path.name


def test_every_scale_value_of_the_shipped_mushra_config_is_a_number(configs):
    # PyYAML reads -.5 as the text "-.5", but -0.5 as a number
    attributes = read_config(configs / "drag_and_drop_mushra.yml")["attributes"]
    for name, attribute in attributes.items():
        for value in [*attribute["values"], attribute["neutral_value"]]:
            assert type(value) in (int, float), f"{name}: {value!r}"


def test_read_config_refuses_a_top_level_key_written_twice(tmp_path):
    path = tmp_path / "config.yml"
    path.write_text("ui:\n  a: 1\nui:\n  b: 2\n", encoding="utf-8")

    with pytest.raises(ValueError) as error:
        read_config(path)
    message = str(error.value)
    assert "config.yml" in message
    assert "'ui'" in message
    assert "line 1" in message and "line 3" in message


def test_read_config_refuses_a_nested_key_written_twice(tmp_path):
    path = tmp_path / "config.yml"
    path.write_text(
        "output: osc\n"
        "ui:\n"
        "  title_fontsize: 20\n"
        "  submit_label: Next\n"
        "  title_fontsize: 30\n", encoding="utf-8")

    with pytest.raises(ValueError, match=r"'title_fontsize'.*line 3.*line 5"):
        read_config(path)


def test_read_config_allows_the_same_key_in_different_blocks(tmp_path):
    path = tmp_path / "config.yml"
    path.write_text(
        "ui:\n  fontsize: 1\nstaircase:\n  fontsize: 2\n"
        "list:\n  - {a: 1}\n  - {a: 2}\n", encoding="utf-8")

    assert read_config(path) == {"ui": {"fontsize": 1},
                                 "staircase": {"fontsize": 2},
                                 "list": [{"a": 1}, {"a": 2}]}


def test_read_config_lets_a_key_override_a_merged_anchor(tmp_path):
    path = tmp_path / "config.yml"
    path.write_text(
        "base: &base {a: 1, b: 2}\n"
        "derived:\n  <<: *base\n  b: 3\n", encoding="utf-8")

    assert read_config(path)["derived"] == {"a": 1, "b": 3}


# ------------------------------------------------------------- load_design
def test_load_design_without_overrides_is_the_design_file(design):
    assert load_design() == design
    assert load_design(None) == design
    assert load_design({}) == design


def test_load_design_merges_a_ui_block_over_the_design_file(design):
    assert design["fontsize"] != 99 and "my_new_key" not in design
    merged = load_design({"fontsize": 99, "my_new_key": "x"})

    assert merged["fontsize"] == 99
    assert merged["my_new_key"] == "x"
    untouched = {key: value for key, value in merged.items()
                 if key not in ("fontsize", "my_new_key")}
    assert untouched == {key: value for key, value in design.items()
                         if key != "fontsize"}


def test_load_design_ignores_none_but_keeps_other_falsy_values(design):
    merged = load_design({
        "fontsize": None, "window_size": None,
        "show_question_separator": False, "task_spacing": 0,
        "screen": ""})

    assert merged["fontsize"] == design["fontsize"]
    assert merged["window_size"] == design["window_size"]
    assert merged["show_question_separator"] is False
    assert merged["task_spacing"] == 0
    assert merged["screen"] == ""


def test_load_design_changes_neither_its_argument_nor_the_next_call(design):
    overrides = {"fontsize": 99, "window_size": None}
    before = copy.deepcopy(overrides)

    merged = load_design(overrides)
    merged["fontcolor"] = "changed"

    assert overrides == before
    assert load_design() == design


def test_load_design_reads_overrides_from_a_yaml_file(tmp_path, design):
    path = tmp_path / "overrides.yml"
    path.write_text("fontsize: 99\nwindow_size: null\n", encoding="utf-8")

    for overrides in (str(path), path):
        merged = load_design(overrides)
        assert merged["fontsize"] == 99
        assert merged["window_size"] == design["window_size"]


def test_load_design_takes_an_empty_overrides_file_as_no_overrides(
        tmp_path, design):
    path = tmp_path / "empty.yml"
    path.write_text("# nothing set\n", encoding="utf-8")
    assert load_design(str(path)) == design


def test_load_design_can_read_another_design_file(tmp_path):
    path = tmp_path / "design.yml"
    path.write_text("fontsize: 20\nfontcolor: '#000000'\n", encoding="utf-8")

    assert load_design(path=str(path)) == {
        "fontsize": 20, "fontcolor": "#000000"}
    assert load_design({"fontsize": 30, "fontcolor": None},
                       path=str(path)) == {
        "fontsize": 30, "fontcolor": "#000000"}

    empty = tmp_path / "empty.yml"
    empty.write_text("", encoding="utf-8")
    assert load_design({"fontsize": 30}, path=str(empty)) == {"fontsize": 30}


@pytest.mark.parametrize("name", [
    "abx.yml", "drag_and_drop_mushra.yml", "scale_testing.yml",
    "staircase_n_afc.yml"])
def test_a_shipped_ui_block_wins_over_the_design_file(configs, design, name):
    ui = read_config(str(configs / name))["ui"]
    merged = load_design(ui)

    for key, value in ui.items():
        assert merged[key] == (design.get(key) if value is None else value)
    for key in set(design) - set(ui):
        assert merged[key] == design[key]
