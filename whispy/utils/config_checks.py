"""The keys whispy reads from its configs, and what each value may be.

This module is the one place that knows every config key. Each block of a
config has a table here (``DESIGN_KEYS``, ``ABX_TEST_KEYS``, ...) that maps a
key to a *rule*: a function that returns ``None`` for a good value, else a
text that says what is allowed ("a whole number from 1 to 10000").
``tests/test_config_keys.py`` reads the source code of whispy and fails when
the code reads a key that its table does not have, or the other way round, so
the tables cannot go stale: **a new config key needs an entry here**.

The checks collect problems, one readable line each, and never stop at the
first one:

- :func:`design_problems`, :func:`experiment_config_problems`,
  :func:`info_screen_problems`, :func:`participant_id_problems` and
  :func:`questionnaire_problems` check one whole file. They find unknown keys
  too, and run before a session (:func:`whispy.check_experiment` and the
  ``check_...`` functions of ``whispy.ui``).
- :func:`schedule_problems`, :func:`attribute_problems` and
  :func:`question_problems` find the mistakes in the structure of one block
  that would stop or change a session. The screen builders and
  ``ExperimentScheduler`` raise for them, so they are found without the
  check above, too.

During a session nothing here runs: there a bad value still falls back to a
default, so that a participant is never stopped.
"""
from __future__ import annotations

import difflib
import math
import os
import re
import string
from typing import (
    Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple)

import yaml

from ._question_ids import question_ids
from .config import _CONFIGS_DIR, load_design, read_config

Rule = Callable[[Any], Optional[str]]

DESIGN_FILE = os.path.normpath(os.path.join(_CONFIGS_DIR, "design.yml"))


# ------------------------------------------------------------------- rules
def _as_number(value: Any) -> Optional[float]:
    """``value`` as a finite float, or ``None``. A quoted number counts."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _as_whole(value: Any) -> Optional[int]:
    """``value`` as the int that the windows make of it, or ``None``."""
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return None
    number = _as_number(value)
    return int(number) if number is not None and number == int(number) else None


def _whole(low: int, high: int = 10000) -> Rule:
    def rule(value: Any) -> Optional[str]:
        number = _as_whole(value)
        if number is None or not low <= number <= high:
            return f"a whole number from {low} to {high}"
        return None
    return rule


def _number(low: float, high: float) -> Rule:
    def rule(value: Any) -> Optional[str]:
        number = _as_number(value)
        if number is None or not low <= number <= high:
            return f"a number from {low:g} to {high:g}"
        return None
    return rule


def _one_of(*allowed: str) -> Rule:
    def rule(value: Any) -> Optional[str]:
        if isinstance(value, str) and value.strip().lower() in allowed:
            return None
        return "one of " + ", ".join(f'"{name}"' for name in allowed)
    return rule


def _optional(rule: Rule) -> Rule:
    """The same rule, but the key may also be left empty (``null``)."""
    def optional_rule(value: Any) -> Optional[str]:
        return None if value is None else rule(value)
    return optional_rule


def _anything(value: Any) -> Optional[str]:
    """No rule: another check knows this value."""
    return None


def _true_false(value: Any) -> Optional[str]:
    # a quoted "false" would count as true
    if isinstance(value, bool) or value in (0, 1) and isinstance(value, int):
        return None
    return "true or false (without quotes)"


def _text(value: Any) -> Optional[str]:
    if isinstance(value, bool):
        return ('a text (without quotes, YAML reads yes, no, on and off as '
                'true or false: write "yes" or "no" in quotes)')
    if value is None or isinstance(value, (dict, list)):
        return "a text (put it in quotes if it contains `: `, `[` or `{`)"
    return None


def _filled_text(value: Any) -> Optional[str]:
    if value is None or not str(value).strip():
        return "a text that is not empty"
    return _text(value)


def _markdown(value: Any) -> Optional[str]:
    """A text that a window formats as it is, so a number stops it."""
    if isinstance(value, str):
        return None
    return _text(value) or 'a text (write a number in quotes, like "1")'


def _filled_markdown(value: Any) -> Optional[str]:
    return _filled_text(value) or _markdown(value)


def _color(value: Any) -> Optional[str]:
    # imported here, so that this module does not need Qt before it is used;
    # QColor needs neither a display nor a QApplication
    from PyQt6.QtGui import QColor

    if isinstance(value, str) and (
            QColor.isValidColorName(value.strip())
            or re.fullmatch(r"\s*(rgb|hsv|hsl)a?\(.+\)\s*", value)):
        return None
    return 'a color in quotes, like "#5cb874" or "white"'


def _border_radius(value: Any) -> Optional[str]:
    if (isinstance(value, (str, int, float)) and not isinstance(value, bool)
            and re.fullmatch(
                r"\s*\d+(\.\d+)?(px|pt|em|ex|%)?(\s+\d+(\.\d+)?(px|pt|em|ex|%)?)*\s*",
                str(value))):
        return None
    return 'a length like "8px"'


def _percent_pair(value: Any) -> Optional[str]:
    if isinstance(value, (list, tuple)) and len(value) == 2:
        numbers = [_as_number(item) for item in value]
        if all(number is not None and 0 < number <= 100 for number in numbers):
            return None
    return "two percentages up to 100, like [75, 80]"


def _window_size(value: Any) -> Optional[str]:
    if isinstance(value, str) and value.strip().lower() == "fullscreen":
        return None
    if isinstance(value, list) and len(value) == 2:
        if all(0 < (_as_whole(item) or 0) <= 100000 for item in value):
            return None
    return '"fullscreen" or a size in pixels, like [1000, 700]'


def _screen(value: Any) -> Optional[str]:
    if value is None or isinstance(value, str):
        return None
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return None
    return '"primary", "cursor", a number (0, 1, ...) or the name of a monitor'


def _positive_or_null(value: Any) -> Optional[str]:
    if value is None or (_as_number(value) or 0) > 0:
        return None
    return "a number above 0, or null for no limit"


def _seed(value: Any) -> Optional[str]:
    if value is None or _text(value) is None:
        return None
    return "a whole number, or null for a new random order in every run"


def _pattern(value: Any) -> Optional[str]:
    """An optional regular expression (empty accepts every answer)."""
    if value is None or value == "":
        return None
    try:
        re.compile(str(value))
    except re.error as error:
        return str(error)
    return None


def _template(*names: str) -> Rule:
    """A text that may use ``{name}`` for each of ``names``."""
    def rule(value: Any) -> Optional[str]:
        if _text(value) is not None:
            return _text(value)
        placeholders = ", ".join("{" + name + "}" for name in names)
        allowed = f"a text that uses only the placeholders {placeholders}"
        try:
            fields = [field for _, field, _, _ in
                      string.Formatter().parse(str(value)) if field is not None]
            if not set(fields) <= set(names):
                return allowed
            str(value).format(**{name: 1 for name in names})
        except (ValueError, IndexError, KeyError, TypeError, AttributeError):
            return allowed
        return None
    return rule


def _filled_list(value: Any) -> Optional[str]:
    if isinstance(value, (list, tuple)) and len(value):
        return None
    return "a list with at least one entry"


_FONTSIZE = _whole(1)
_GAP = _whole(0)


# -------------------------------------------------- the look (`design.yml`)
# Every key of configs/design.yml, and a few more that take their default from
# another key there. Each `ui:` block may override any of them.
DESIGN_KEYS: Dict[str, Rule] = {
    "screen": _screen,
    "window_size": _window_size,
    "window_background_color": _color,
    "fontcolor": _color,
    "fontsize": _FONTSIZE,
    "button_size": _whole(1),
    "button_fontsize": _FONTSIZE,
    "button_spacing": _GAP,
    "button_border_radius": _border_radius,
    "button_scale": _number(0, 100),
    "button_background_color": _color,
    "button_text_color": _color,
    "button_border_color": _color,
    "button_hover_background_color": _color,
    "button_selected_background_color": _color,
    "button_selected_text_color": _color,
    "button_disabled_background_color": _color,
    "button_disabled_text_color": _color,
    "button_fontcolor": _color,
    "button_color_initial": _color,
    "button_color_clicked": _color,
    "button_color_active": _color,
    "task_fontsize": _FONTSIZE,
    "task_spacing": _GAP,
    "info_max_text_width": _positive_or_null,
    "content_area_size": _percent_pair,
    "content_top_share": _number(0, 1),
    "hint_fontsize": _FONTSIZE,
    "submit_button_fontsize": _FONTSIZE,
    "submit_hint_fontsize": _FONTSIZE,
    "submit_hint_spacing": _GAP,
    "progress_bar_color": _color,
    "progress_bar_background_color": _color,
    "progress_fontsize": _FONTSIZE,
    "listen_label_fontsize": _FONTSIZE,
    "answer_label_fontsize": _FONTSIZE,
    "x_button_gap": _GAP,
    "tile_fontsize": _FONTSIZE,
    "question_fontsize": _FONTSIZE,
    "scale_label_fontsize": _FONTSIZE,
    "play_button_fontsize": _FONTSIZE,
    "scale_button_size": _whole(1),
    "question_spacing": _GAP,
    "prompt_scale_spacing": _GAP,
    "questions_area_height": _number(5, 100),
    "question_alignment": _one_of("left", "center"),
    "show_question_separator": _true_false,
    "question_separator_color": _color,
    "play_button_spacing": _GAP,
    "slider_groove_color": _color,
    "slider_fill_color": _color,
    "slider_handle_color": _color,
    "slider_tick_color": _color,
    "rating_area_background_color": _color,
    "edge_color": _color,
    "response_boxes_color": _color,
}
# The keys of design.yml that may be empty there: the windows then use
# another size. In a `ui:` block every key may be empty (`load_design`
# ignores it), so a commented placeholder does no harm.
_EMPTY_IN_DESIGN = {
    "screen", "info_max_text_width", "submit_button_fontsize",
    "submit_hint_fontsize", "progress_fontsize", "listen_label_fontsize",
    "answer_label_fontsize", "tile_fontsize", "play_button_fontsize"}

# ------------------------------------ wording and behavior in a `ui:` block
_PROGRESS_KEYS: Dict[str, Rule] = {
    "show_progress": _true_false,
    "progress_text": _template("current", "total", "remaining"),
}
_SUBMIT_KEYS: Dict[str, Rule] = {
    "submit_hint": _text,
    "submit_button_text": _text,
}
MUSHRA_UI_KEYS: Dict[str, Rule] = {
    **_PROGRESS_KEYS,
    "autoplay_reference": _true_false,
    "autoplay_delay": _number(0, 3600),
    "block_message": _optional(_template(
        "attribute", "block_name", "section_name", "block", "section",
        "reference", "test", "block_changed", "section_changed", "progress")),
}
ABX_UI_KEYS: Dict[str, Rule] = {
    **_PROGRESS_KEYS, **_SUBMIT_KEYS,
    "listen_label": _text,
    "answer_label": _text,
}
NAFC_UI_KEYS: Dict[str, Rule] = {**_PROGRESS_KEYS, **_SUBMIT_KEYS}
SCALE_TEST_UI_KEYS: Dict[str, Rule] = {
    **_PROGRESS_KEYS, **_SUBMIT_KEYS, "play_button_text": _text}
QUESTIONNAIRE_UI_KEYS: Dict[str, Rule] = {
    "questionnaire_size": _percent_pair,
    "enumerate": _true_false,
    "section_spacing": _GAP,
    "section_fontsize": _FONTSIZE,
    "width_numeric_response": _whole(1),
    "width_text_response": _whole(1),
    "text_box_number_of_lines": _whole(1),
}
PARTICIPANT_ID_UI_KEYS: Dict[str, Rule] = {
    "prompt": _text,
    "placeholder": _text,
    "submit_button_text": _text,
    "invalid_hint": _text,
    "pattern": _pattern,
    "separator": _text,
    "fields": _anything,  # see participant_id_problems
}
PARTICIPANT_ID_FIELD_KEYS: Dict[str, Rule] = {
    "prompt": _optional(_text),
    "placeholder": _text,
    "pattern": _pattern,
}
# The look of the info screens comes from design.yml alone: the notebooks
# read only these keys of welcome.yml and thanks.yml.
INFO_SCREEN_UI_KEYS: Dict[str, Rule] = {
    "message": _filled_markdown,
    "fullscreen": _true_false,
}

# `ui:` keys that a window reads without a default (from the `ui:` block
# merged with design.yml), so a missing one stops it.
MUSHRA_REQUIRED_UI_KEYS = (
    "window_size", "window_background_color", "fontcolor", "fontsize",
    "task_fontsize", "task_spacing", "button_fontsize", "button_size",
    "button_spacing", "rating_area_background_color", "edge_color",
    "button_color_initial", "button_color_clicked", "button_color_active",
    "button_fontcolor", "content_area_size", "autoplay_reference",
    "autoplay_delay")
QUESTIONNAIRE_REQUIRED_UI_KEYS = (
    "window_size", "window_background_color", "fontcolor",
    "response_boxes_color", "questionnaire_size", "question_fontsize",
    "question_spacing", "section_fontsize", "section_spacing",
    "width_text_response", "width_numeric_response",
    "text_box_number_of_lines")

# ------------------------------------------------ the blocks of a test config
SOUND_DEVICE_ENTRY_KEYS: Dict[str, Rule] = {"file": _anything}
OSC_KEYS: Dict[str, Rule] = {
    "ip": _filled_text,
    "port": _whole(1, 65535),
    "stop_address": _anything,
    "stop_args": _anything,
    "stimuli": _anything,
}
OSC_ENTRY_KEYS: Dict[str, Rule] = {"address": _anything, "args": _anything}

BLOCK_ITEM_KEYS: Dict[str, Rule] = {
    "block_name": _optional(_text), "section": _anything}
SECTION_KEYS: Dict[str, Rule] = {
    "section_name": _optional(_text),
    "attribute": _anything,
    "reference": _anything,
    "test": _anything,
}
ATTRIBUTE_KEYS: Dict[str, Rule] = {
    "task": _filled_markdown,
    "description": _markdown,
    "neutral_value": _anything,
    "values": _anything,
    "labels": _anything,
}

ABX_TEST_KEYS: Dict[str, Rule] = {"shuffle_ab": _true_false}
ABX_TRIAL_KEYS: Dict[str, Rule] = {
    "task": _filled_text, "block_name": _optional(_text)}
# the stimulus ids are checked by check_stimuli
ABX_PAIR_KEYS: Dict[str, Rule] = {
    "a": _anything, "b": _anything, "name": _optional(_text)}
ABX_EXPERIMENT_KEYS: Dict[str, Rule] = {
    "repetitions": _whole(1), "shuffle_trials": _true_false, "seed": _seed}

SCALE_TEST_TRIAL_KEYS: Dict[str, Rule] = {"task": _filled_text}
QUESTION_KEYS: Dict[str, Rule] = {
    "id": _filled_text,
    "prompt": _filled_text,
    "scale_type": _text,
    "interaction_method": _one_of("buttons", "slider", "bipolar_slider"),
    "scale_range": _anything,  # see question_problems
    "labels": _anything,
}

NAFC_TEST_KEYS: Dict[str, Rule] = {
    "n_choices": _whole(2, 100),
    "shuffle_choices": _true_false,
    "single_replay": _true_false,
    "autoplay": _true_false,
    "autoplay_gap": _number(0, 3600),
}
STAIRCASE_TRIAL_KEYS: Dict[str, Rule] = {
    "task": _filled_text,
    "standard": _anything,
    "levels": _filled_list,
    "block_name": _optional(_text),
    "section_name": _optional(_text),
}
# the keyword arguments of `Staircase`
STAIRCASE_KEYS: Dict[str, Rule] = {
    "n_up": _whole(1),
    "n_down": _whole(1),
    "step": _whole(1),
    "big_step": _optional(_whole(1)),
    "reversals_for_big_step": _whole(0),
    "start_index": _whole(-10000),
    "max_reversals": _whole(1, 10**6),
    "max_trials": _whole(1, 10**6),
    "reversals_for_threshold": _whole(1, 10**6),
}

QUESTIONNAIRE_SECTION_KEYS: Dict[str, Rule] = {
    "section": _optional(_text), "prompt": _text, "questions": _anything}
QUESTIONNAIRE_QUESTION_KEYS: Dict[str, Rule] = {
    "question": _filled_text,
    "prompt": _text,
    "type": _anything,
    "required": _true_false,
    "options": _anything,
    "other_question": _anything,
    "depends_on": _anything,
}
OTHER_QUESTION_KEYS: Dict[str, Rule] = {
    "other_question_value": _anything, "prompt": _text, "type": _anything}
DEPENDS_ON_KEYS: Dict[str, Rule] = {
    "question": _anything, "value": _anything, "values": _anything}

# The question types `Questionnaire` builds
# (tests/test_questionnaire_check.py keeps the two in step).
SUPPORTED_QUESTION_TYPES = (
    "text", "text_box", "single_choice", "multiple_choice", "numeric")

_COMMON_BLOCKS = ("output", "SoundDevice", "OSCHandler", "ui")
# test -> the blocks at the top level of its config, and its `ui:` keys
TESTS: Dict[str, Tuple[Tuple[str, ...], Dict[str, Rule]]] = {
    "abx": (
        _COMMON_BLOCKS + ("test", "trial", "pairs", "experiment"),
        ABX_UI_KEYS),
    "mushra": (
        _COMMON_BLOCKS + ("attributes", "experiment"), MUSHRA_UI_KEYS),
    "scale_test": (
        _COMMON_BLOCKS + ("trial", "questions", "per_stimulus_questions",
                          "experiment"),
        SCALE_TEST_UI_KEYS),
    "staircase": (
        _COMMON_BLOCKS + ("test", "trial", "staircase"), NAFC_UI_KEYS),
}
# design.yml is merged below every `ui:` block, so a key of any of them works
# there too (`show_progress: false` in design.yml is for all tests)
ALL_UI_KEYS: Dict[str, Rule] = {
    **QUESTIONNAIRE_UI_KEYS, **PARTICIPANT_ID_UI_KEYS, **MUSHRA_UI_KEYS,
    **ABX_UI_KEYS, **NAFC_UI_KEYS, **SCALE_TEST_UI_KEYS, **DESIGN_KEYS}


# ----------------------------------------------------------------- helpers
def _name(where: str, key: Any) -> str:
    """How a message names ``key`` of the block ``where``."""
    if not where:
        return f"`{key}`"
    if where.isidentifier():
        return f"`{where}: {key}`"
    return f"{where}: `{key}`"


def _show(value: Any) -> str:
    """``value`` as it is written in a message, cut if it is long."""
    if value is None:
        return "empty"
    text = repr(value)
    return text if len(text) <= 80 else text[:77] + "..."


def _unknown_key(where: str, key: Any, known: Iterable[Any]) -> str:
    """The message for a key that whispy does not read, with a suggestion."""
    known = [str(name) for name in known]
    close = difflib.get_close_matches(str(key), known, n=1)
    if close:
        hint = f"did you mean `{close[0]}`?"
    elif len(known) <= 12:
        hint = "known here: " + ", ".join(known)
    else:
        hint = "configs/design.yml lists the keys for the look"
    return f"{_name(where, key)} is not a key that whispy knows ({hint})."


def _value_problem(where: str, key: Any, value: Any, rule: Rule) -> List[str]:
    allowed = rule(value)
    if allowed is None:
        return []
    if rule is _pattern:
        return [f"{_name(where, key)} is not a valid regular expression "
                f"({allowed}): {value!r}."]
    return [f"{_name(where, key)} must be {allowed}, but it is {_show(value)}."]


def _block_problems(
        block: Any, rules: Mapping[str, Rule], where: str, *,
        required: Iterable[str] = (), empty_is_ok: bool = False) -> List[str]:
    """Check one mapping: unknown keys, missing keys and bad values."""
    if not isinstance(block, dict):
        return [f"{_place(where)} must be a mapping (lines of `key: value`), "
                f"but it is {_show(block)}."]
    problems = [_unknown_key(where, key, rules)
                for key in block if key not in rules]
    for key in required:
        if key not in block:
            problems.append(f"{_name(where, key)} is missing.")
    for key, rule in rules.items():
        if key in block and not (block[key] is None and empty_is_ok):
            problems += _value_problem(where, key, block[key], rule)
    return problems


def _place(where: str) -> str:
    """How a message starts that is about the block ``where`` itself."""
    return f"`{where}:`" if where.isidentifier() else f"{where}:"


def _ui_problems(
        config: Mapping[str, Any], own_keys: Mapping[str, Rule],
        required: Sequence[str] = ()) -> List[str]:
    """Check the ``ui:`` block of a config, together with ``design.yml``."""
    ui = config.get("ui")
    if ui is None:
        ui = {}
    if not isinstance(ui, dict):
        return [f"`ui:` must be a mapping of settings, but it is {_show(ui)}."]
    rules = {**DESIGN_KEYS, **own_keys}
    problems = []
    for key in ui:
        if key in rules:
            continue
        if key in ALL_UI_KEYS:
            problems.append(
                f"{_name('ui', key)} has no effect here: only another test or "
                "window reads it. Remove it.")
        else:
            problems.append(_unknown_key("ui", key, rules))
    known = {key: value for key, value in ui.items() if key in rules}
    problems += _block_problems(known, rules, "ui", empty_is_ok=True)

    if required:
        try:
            merged = load_design(ui)
        except (OSError, ValueError, yaml.YAMLError, TypeError):
            return problems  # design_problems reports design.yml itself
        problems += [
            f"{_name('ui', key)} is missing (add it to the `ui:` block or to "
            "configs/design.yml)."
            for key in required if merged.get(key) is None]
    return problems


def _is_list(value: Any) -> bool:
    """Whether ``value`` can be walked like a YAML list."""
    return not isinstance(value, (str, bytes, dict)) and hasattr(
        value, "__len__") and hasattr(value, "__iter__")


def load_config(source: Any) -> Tuple[Any, List[str]]:
    """Read a config; return it and the problems that kept it from loading."""
    try:
        return read_config(source), []
    except FileNotFoundError:
        return None, ["the file does not exist."]
    except OSError as error:
        return None, [f"the file cannot be read: {error}"]
    except yaml.YAMLError as error:
        return None, [
            "the file is not valid YAML. The usual causes are wrong "
            f"indentation, a tab, or a text that needs quotes. {error}"]
    except ValueError as error:  # a key that is written twice, not UTF-8
        return None, [str(error)]


def raise_problems(sections: Iterable[Tuple[Any, Sequence[str]]]) -> None:
    """Raise one ``ValueError`` with the problems of every file, if any.

    ``sections`` holds ``(source, problems)`` pairs; ``source`` is what the
    caller passed as config: a path, or a loaded config.
    """
    sections = [(source, problems) for source, problems in sections if problems]
    if not sections:
        return
    total = sum(len(problems) for _, problems in sections)
    lines = [f"The setup is not ready: {total} problem(s). Correct them, save "
             "the file and run the notebook again."]
    for source, problems in sections:
        name = "(loaded config)" if isinstance(source, (dict, list)) else source
        lines.append(f"\n{name}:")
        lines += [f"- {problem}" for problem in problems]
    raise ValueError("\n".join(lines))


# --------------------------------------- structure, raised by the builders
def _sections(experiment: Any) -> List[Tuple[str, Dict[str, Any]]]:
    """Every well-formed section of an ``experiment:`` list, with its place."""
    found = []
    for b_number, entry in enumerate(experiment, start=1):
        items = entry.get("block") if isinstance(entry, dict) else None
        number = 0
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict) or "section" not in item:
                continue
            number += 1
            section = item["section"]
            if isinstance(section, dict):
                name = section.get("section_name")
                found.append((
                    f"experiment, block {b_number}, section {number}"
                    + (f" ({name!r})" if name is not None else ""), section))
    return found


def schedule_problems(experiment: Any) -> List[str]:
    """Problems of an ``experiment:`` list (MUSHRA, scale testing).

    Every entry is a ``block``: a list that holds at least one ``section``,
    each with a filled ``test`` list. A block or section that breaks this
    would be left out, or stop the schedule with an unclear error.
    """
    if not _is_list(experiment) or not len(experiment):
        return ["`experiment:` must be a list with at least one `- block:`, "
                f"but it is {_show(experiment)}."]
    problems = []
    for number, entry in enumerate(experiment, start=1):
        where = f"experiment, block {number}"
        items = entry.get("block") if isinstance(entry, dict) else None
        if not _is_list(items):
            problems.append(
                f"{where}: must be `- block:` with a list of sections below "
                f"it, but it is {_show(entry)}.")
            continue
        for item in items:
            if not isinstance(item, dict):
                problems.append(
                    f"{where}: must hold `- block_name:` and `- section:` "
                    f"entries, but one is {_show(item)}.")
            elif "section" in item and not isinstance(item["section"], dict):
                problems.append(
                    f"{where}: a `- section:` has no settings. Indent its "
                    "lines (`section_name:`, `test:`, ...) below it, two "
                    "spaces more than the word `section`.")
        if not any(isinstance(item, dict) and "section" in item
                   for item in items):
            problems.append(f"{where}: has no `- section:`.")
    for where, section in _sections(experiment):
        test = section.get("test")
        if not _is_list(test) or not len(test):
            problems.append(
                f"{where}: `test` must be a list with at least one stimulus "
                f"id, like [2, 3], but it is {_show(test)}.")
    return problems


def _increasing_numbers(values: Any) -> Optional[List[float]]:
    if not _is_list(values):
        return None
    numbers = [_as_number(value) for value in values]
    if len(numbers) < 2 or None in numbers:
        return None
    if any(after <= before for before, after in zip(numbers, numbers[1:])):
        return None
    return numbers


def attribute_problems(config: Mapping[str, Any]) -> List[str]:
    """Problems between ``attributes:`` and ``experiment:`` of a MUSHRA config.

    Every section names a defined attribute, and every attribute has what
    the rating window reads: ``task``, ``description``, ``values``,
    ``labels`` and ``neutral_value``.
    """
    attributes = config.get("attributes")
    if not isinstance(attributes, dict) or not attributes:
        return ["`attributes:` must define at least one rating scale, but it "
                f"is {_show(attributes)}."]
    names = ", ".join(str(name) for name in attributes)
    problems = []
    experiment = config.get("experiment")
    for where, section in _sections(experiment if _is_list(experiment) else []):
        attribute = section.get("attribute")
        try:
            defined = attribute in attributes
        except TypeError:  # a list or a mapping
            defined = False
        if not defined:
            close = difflib.get_close_matches(
                str(attribute), [str(name) for name in attributes], n=1)
            hint = f"Did you mean `{close[0]}`? " if close else ""
            problems.append(
                f"{where}: `attribute` is {_show(attribute)}, which is not "
                f"defined under `attributes:`. {hint}Defined: {names}.")

    for name, attribute in attributes.items():
        where = f"attributes, {name!r}"
        if not isinstance(attribute, dict):
            problems.append(
                f"{where}: must have the settings {', '.join(ATTRIBUTE_KEYS)} "
                f"below it, but it is {_show(attribute)}.")
            continue
        problems += [f"{_name(where, key)} is missing."
                     for key in ATTRIBUTE_KEYS if key not in attribute]
        for key, rule in ATTRIBUTE_KEYS.items():
            if key in attribute:
                problems += _value_problem(where, key, attribute[key], rule)

        if "values" in attribute:
            values = _increasing_numbers(attribute["values"])
            if values is None:
                problems.append(
                    f"{where}: `values` must be a list of at least two "
                    "numbers from low to high, like [0, 0.5, 1], but it is "
                    f"{_show(attribute['values'])}.")
        else:
            values = None
        labels = attribute.get("labels")
        if labels is not None:
            count = len(attribute["values"]) if values is not None else None
            if not _is_list(labels):
                problems.append(
                    f"{where}: `labels` must be a list with one entry for "
                    f"each value, but it is {_show(labels)}.")
            else:
                if count is not None and len(labels) != count:
                    problems.append(
                        f"{where}: `labels` has {len(labels)} entries, but "
                        f"`values` has {count}. Give one label for each "
                        "value (null for no label).")
                problems += _label_problems(labels, where, _optional(_text))
        if "neutral_value" in attribute:
            neutral = _as_number(attribute["neutral_value"])
            if neutral is None or (values is not None
                                   and not values[0] <= neutral <= values[-1]):
                between = (f" from {values[0]:g} to {values[-1]:g}, as in "
                           "`values`" if values is not None else "")
                problems.append(
                    f"{where}: `neutral_value` must be a number{between}, "
                    f"but it is {_show(attribute['neutral_value'])}.")
    return problems


def _label_problems(labels: Any, where: str, rule: Rule) -> List[str]:
    return [
        f"{where}: `labels`, entry {number} must be {rule(label)}, but it is "
        f"{_show(label)}."
        for number, label in enumerate(labels, start=1)
        if rule(label) is not None]


def question_problems(questions: Any, where: str = "questions") -> List[str]:
    """Problems of one list of rating scales (scale testing).

    ``ScaleTest`` replaces each of these by a default during a session, so
    the participant would answer another question than the config asks.
    """
    if not _is_list(questions):
        hint = ""
        if isinstance(questions, dict) and where == "questions":
            hint = (" To ask other questions for some stimuli, write them "
                    "under `per_stimulus_questions:` and keep `questions:` "
                    "as the list for all others.")
        return [f"{_place(where)} must be a list of questions (each starts "
                f"with `- id:`), but it is {_show(questions)}.{hint}"]
    problems = []
    ids = question_ids(questions)
    repeated = sorted({qid for qid in ids if ids.count(qid) > 1})
    if repeated:
        problems.append(
            f"{_place(where)} every question needs its own `id`; repeated: "
            + ", ".join(repr(qid) for qid in repeated) + ".")
    for number, question in enumerate(questions, start=1):
        place = f"{where}, entry {number}"
        if not isinstance(question, dict):
            problems.append(f"{place}: must be a mapping (`id`, `prompt`, "
                            f"...), but it is {_show(question)}.")
            continue
        if question.get("id") is not None:
            place += f" ({str(question['id'])!r})"
        for key, rule in QUESTION_KEYS.items():
            if key in question:
                problems += _value_problem(place, key, question[key], rule)
        method = str(question.get("interaction_method", "buttons")).lower()
        problems += _scale_problems(question, method, place)
    return problems


def _scale_problems(question: Mapping[str, Any], method: str,
                    place: str) -> List[str]:
    """The ``scale_range`` and the ``labels`` of one question."""
    default = [-5, 5] if method == "bipolar_slider" else [1, 5]
    scale_range = question.get("scale_range", default)
    ends = ([_as_whole(end) for end in scale_range]
            if _is_list(scale_range) and len(scale_range) == 2 else [None])
    if None in ends or ends[0] >= ends[1]:
        return [f"{place}: `scale_range` must be two whole numbers from low "
                f"to high, like {default}, but it is {_show(scale_range)}."]
    low, high = ends
    steps = high - low + 1

    problems = []
    if max(abs(low), abs(high)) > 10**9:
        problems.append(f"{place}: `scale_range` {_show(scale_range)} is too "
                        "large.")
    if method == "slider" and steps == 2:
        problems.append(
            f"{place}: `scale_range` {_show(scale_range)} gives a slider with "
            "only two positions, because a slider moves in whole numbers. Use "
            "a wider range, like [0, 100].")
    if method == "bipolar_slider" and low != -high:
        problems.append(
            f"{place}: `scale_range` of a bipolar_slider must have the 0 in "
            f"its middle, like [-5, 5], but it is {_show(scale_range)}.")

    labels = question.get("labels")
    if labels is None or (_is_list(labels) and not len(labels)):
        return problems
    counts = {"slider": (1, 2), "bipolar_slider": (1, 2, 3)}.get(
        method, (2, steps))
    if not _is_list(labels) or len(labels) not in counts:
        wanted = {
            "slider": "two entries, [left, right]",
            "bipolar_slider": "two or three entries, [left, center, right]",
        }.get(method, "two entries, [left, right], or one for each of the "
                      f"{steps} buttons")
        problems.append(f"{place}: `labels` must be a list with {wanted}, but "
                        f"it is {_show(labels)}.")
    else:
        problems += _label_problems(labels, place, _text)
    return problems


def per_stimulus_problems(
        own_questions: Any, stimuli: Iterable[Any]) -> List[str]:
    """Problems of ``per_stimulus_questions:``, given the ids that are shown."""
    if own_questions is None:
        return []
    if not isinstance(own_questions, dict):
        return ["`per_stimulus_questions:` must map stimulus ids to lists of "
                f"questions, but it is {_show(own_questions)}."]
    stimuli = list(stimuli)
    # `scale_test_screens` looks up an id as it is, then as a text
    used = {stimulus if stimulus in own_questions else str(stimulus)
            for stimulus in stimuli
            if not isinstance(stimulus, (dict, list))}
    names = [str(stimulus) for stimulus in stimuli]
    problems = []
    for stimulus, questions in own_questions.items():
        if stimulus not in used:
            close = difflib.get_close_matches(str(stimulus), names, n=1)
            hint = (f"did you mean `{close[0]}`?" if close else
                    "used there: " + ", ".join(dict.fromkeys(names)))
            problems.append(
                f"{_name('per_stimulus_questions', stimulus)} is no stimulus "
                f"of the `experiment:` block ({hint}).")
        problems += question_problems(
            questions, f"per_stimulus_questions: {stimulus}")
    return problems


def shown_stimuli(experiment: Any) -> List[Any]:
    """The ids in every ``test`` list of an ``experiment:`` list."""
    if not _is_list(experiment):
        return []
    return [stimulus for _, section in _sections(experiment)
            if _is_list(section.get("test")) for stimulus in section["test"]]


# ------------------------------------------------------------ whole files
def design_problems(design: Any = DESIGN_FILE) -> List[str]:
    """Problems of ``configs/design.yml``, the look that all windows share."""
    cfg, problems = load_config(design)
    if problems or cfg is None:
        return problems
    problems = _block_problems(cfg, ALL_UI_KEYS, "", empty_is_ok=True)
    if isinstance(cfg, dict):
        problems += [
            f"{_name('', key)} is empty. Give it a value (a color needs "
            "quotes), or remove the line."
            for key, value in cfg.items()
            if value is None and key in ALL_UI_KEYS
            and key not in _EMPTY_IN_DESIGN | {"block_message"}]
    return problems


def _whole_config(source: Any) -> Tuple[Dict[str, Any], List[str]]:
    """Read a config that must be a mapping."""
    cfg, problems = load_config(source)
    if not problems and not isinstance(cfg, dict):
        problems = [f"the config must be a mapping of blocks, but it is "
                    f"{_show(cfg)}."]
    return (cfg, []) if not problems else ({}, problems)


def info_screen_problems(info_screen: Any) -> List[str]:
    """Problems of an info screen config (``welcome.yml``, ``thanks.yml``)."""
    cfg, problems = _whole_config(info_screen)
    if problems:
        return problems
    problems = _block_problems(cfg, {"ui": _anything}, "", required=["ui"])
    if "ui" in cfg:
        problems += _block_problems(
            cfg["ui"], INFO_SCREEN_UI_KEYS, "ui", required=["message"])
    return problems


def participant_id_problems(participant_id: Any) -> List[str]:
    """Problems of a participant id config."""
    cfg, problems = _whole_config(participant_id)
    if problems:
        return problems
    problems = _block_problems(cfg, {"ui": _anything}, "")
    problems += _ui_problems(cfg, PARTICIPANT_ID_UI_KEYS)
    ui = cfg.get("ui")
    fields = ui.get("fields") if isinstance(ui, dict) else None
    if fields is None:
        return problems
    if not isinstance(fields, list):
        return problems + ["`ui: fields` must be a list with one entry for "
                           f"each text field, but it is {_show(fields)}."]
    for number, entry in enumerate(fields, start=1):
        where = f"`ui: fields`, entry {number}"
        problems += _block_problems(entry, PARTICIPANT_ID_FIELD_KEYS, where)
    return problems


def _option_text(value: Any) -> str:
    # how `Questionnaire` shows an option: YAML reads a bare yes/no as a bool
    return ("yes" if value else "no") if isinstance(value, bool) else str(value)


def questionnaire_problems(questionnaire: Any) -> List[str]:
    """Problems of a questionnaire config."""
    cfg, problems = _whole_config(questionnaire)
    if problems:
        return problems
    problems = _block_problems(
        cfg, {"ui": _anything, "questionnaire": _anything}, "")
    problems += _ui_problems(
        cfg, QUESTIONNAIRE_UI_KEYS, QUESTIONNAIRE_REQUIRED_UI_KEYS)

    sections = cfg.get("questionnaire")
    if not isinstance(sections, list) or not sections:
        return problems + ["`questionnaire:` must be a list of sections, but "
                           f"it is {_show(sections)}."]
    questions: List[Tuple[str, str, Dict[str, Any]]] = []
    for number, section in enumerate(sections, start=1):
        if not isinstance(section, dict):
            problems.append(f"section {number}: must be a mapping (`section`, "
                            f"`questions`), but it is {_show(section)}.")
            continue
        name = section.get("section", number)
        where = f"section {name!r}"
        problems += _block_problems(section, QUESTIONNAIRE_SECTION_KEYS, where)
        entries = section.get("questions", [])
        if not isinstance(entries, list):
            problems.append(f"{where}: `questions` must be a list, but it is "
                            f"{_show(entries)}.")
            continue
        for q_number, question in enumerate(entries, start=1):
            if not isinstance(question, dict):
                problems.append(
                    f"{where}, question {q_number}: must be a mapping "
                    f"(`question`, `type`, ...), but it is {_show(question)}.")
                continue
            place = f"{where}, question {question.get('question', q_number)!r}"
            problems += _questionnaire_question_problems(question, place)
            questions.append((str(name), place, question))
    return problems + _dependency_problems(questions)


def _question_type(question: Mapping[str, Any], default: str = "") -> str:
    return str(question.get("type", default)).strip().lower()


def _questionnaire_question_problems(
        question: Mapping[str, Any], where: str) -> List[str]:
    problems = _block_problems(
        question, QUESTIONNAIRE_QUESTION_KEYS, where, required=["question"])
    supported = ", ".join(SUPPORTED_QUESTION_TYPES)
    qtype = _question_type(question)
    if qtype not in SUPPORTED_QUESTION_TYPES:
        problems.append(f"{where}: unsupported type {question.get('type')!r} "
                        f"(use one of {supported}).")
    options = question.get("options")
    texts: List[str] = []
    if qtype in ("single_choice", "multiple_choice"):
        # without options there is nothing to click: a required question
        # could never be answered
        if not isinstance(options, list) or not options:
            problems.append(f"{where}: `options` must be a list with at least "
                            f"one entry, but it is {_show(options)}.")
        else:
            for number, option in enumerate(options, start=1):
                if option is None or isinstance(option, (dict, list)):
                    problems.append(
                        f"{where}: `options`, entry {number} must be "
                        f"{_text(None)}, but it is {_show(option)}.")
            texts = [_option_text(option) for option in options]

    other = question.get("other_question")
    if other is None:
        return problems
    place = f"{where}, other_question"
    if qtype != "single_choice":
        problems.append(f"{place}: works only with type single_choice.")
        return problems
    problems += _block_problems(other, OTHER_QUESTION_KEYS, place)
    if not isinstance(other, dict):
        return problems
    other_type = _question_type(other, "text")
    typed = ("text", "text_box", "numeric")
    if other_type not in typed:
        problems.append(f"{place}: unsupported type {other.get('type')!r} "
                        f"(use one of {', '.join(typed)}).")
    value = other.get("other_question_value")
    if texts and _option_text(value) not in texts:
        problems.append(
            f"{place}: `other_question_value` must be one of the options "
            f"({', '.join(texts)}), but it is {_show(value)}.")
    return problems


def _dependency_problems(
        questions: Sequence[Tuple[str, str, Mapping[str, Any]]]) -> List[str]:
    """Repeated question ids, and ``depends_on`` that can never work."""
    problems = []
    seen: Dict[Tuple[str, str], int] = {}
    by_id: Dict[str, List[Mapping[str, Any]]] = {}
    for section, where, question in questions:
        qid = str(question.get("question", ""))
        by_id.setdefault(qid, []).append(question)
        seen[section, qid] = seen.get((section, qid), 0) + 1
        if qid and seen[section, qid] == 2:
            problems.append(f"{where}: this `question` name is used twice in "
                            "the section, so the results cannot tell the "
                            "answers apart.")
    for _, where, question in questions:
        depends_on = question.get("depends_on")
        if depends_on is None:
            continue
        place = f"{where}, depends_on"
        problems += _block_problems(
            depends_on, DEPENDS_ON_KEYS, place, required=["question"])
        if not isinstance(depends_on, dict) or "question" not in depends_on:
            continue
        name = str(depends_on["question"]).strip()
        controllers = by_id.get(name, [])
        if len(controllers) != 1 or controllers[0] is question:
            what = ("is this question itself" if controllers[:1] == [question]
                    else "is not a question of this file" if not controllers
                    else "is the name of more than one question")
            close = difflib.get_close_matches(name, by_id, n=1)
            hint = (f" (did you mean `{close[0]}`?)"
                    if close and not controllers else "")
            problems.append(f"{place}: {name!r} {what}{hint}.")
            continue
        wanted = depends_on.get("values", depends_on.get("value"))
        wanted = wanted if isinstance(wanted, list) else [wanted]
        wanted = [_option_text(value) for value in wanted if value is not None]
        options = controllers[0].get("options")
        if _question_type(controllers[0]) in (
                "single_choice", "multiple_choice") and isinstance(options, list):
            texts = [_option_text(option) for option in options]
            # an answer typed into the "other" field counts as the answer
            if controllers[0].get("other_question") is not None:
                continue
            lowered = [text.strip().lower() for text in texts]
            problems += [
                f"{place}: {value!r} is not an option of the question "
                f"{name!r} ({', '.join(texts)}), so this question would not "
                "be shown for it."
                for value in wanted if value.strip().lower() not in lowered]
        elif _question_type(controllers[0]) == "numeric":
            problems += [
                f"{place}: {value!r} is not a number, but the question "
                f"{name!r} is numeric."
                for value in wanted
                if _as_number(value.strip().replace(",", ".")) is None]
    return problems


def experiment_config_problems(test: str, config: Any) -> List[str]:
    """Problems of the config of one listening test.

    The stimulus files and ids are the task of
    :func:`whispy.utils.check_stimuli`.

    Parameters
    ----------
    test : str
        ``"abx"``, ``"mushra"``, ``"scale_test"`` or ``"staircase"``.
    config : str, os.PathLike or dict
        The config of the experiment.
    """
    cfg, problems = _whole_config(config)
    if problems:
        return problems
    blocks, ui_keys = TESTS[test]
    problems = [_unknown_key("", key, blocks) for key in cfg
                if key not in blocks]
    problems += _handler_problems(cfg)
    problems += _ui_problems(
        cfg, ui_keys, MUSHRA_REQUIRED_UI_KEYS if test == "mushra" else ())
    problems += {
        "abx": _abx_problems,
        "mushra": _mushra_problems,
        "scale_test": _scale_test_problems,
        "staircase": _staircase_problems,
    }[test](cfg)
    return problems


def _handler_problems(cfg: Mapping[str, Any]) -> List[str]:
    """Unknown keys in the block of the selected output, and its settings.

    ``check_stimuli`` checks everything else there. The block of the other
    output is not read, so it is not checked.
    """
    problems = []
    output = str(cfg.get("output", "sounddevice")).strip().lower()
    if output == "sounddevice" and isinstance(cfg.get("SoundDevice"), dict):
        for stimulus, entry in cfg["SoundDevice"].items():
            if isinstance(entry, dict):
                # `SoundDevice` keeps the loaded sound in the config as
                # "signal", so a dict that a handler was built from has it
                keys = {key: value for key, value in entry.items()
                        if key != "signal"}
                problems += _block_problems(
                    keys, SOUND_DEVICE_ENTRY_KEYS, f"SoundDevice, {stimulus!r}")
    elif output == "osc" and isinstance(cfg.get("OSCHandler"), dict):
        problems += _block_problems(cfg["OSCHandler"], OSC_KEYS, "OSCHandler")
        stimuli = cfg["OSCHandler"].get("stimuli")
        for stimulus, entry in (
                stimuli.items() if isinstance(stimuli, dict) else ()):
            if isinstance(entry, dict):
                problems += _block_problems(
                    entry, OSC_ENTRY_KEYS, f"OSCHandler, stimuli, {stimulus!r}")
    return problems


def _named_block(
        cfg: Mapping[str, Any], key: str, rules: Mapping[str, Rule],
        required: Iterable[str] = ()) -> List[str]:
    """Check the block ``key``; without required keys it may be left out."""
    if cfg.get(key) is None:
        return [f"`{key}:` is missing or empty; it needs "
                + ", ".join(f"`{name}`" for name in required) + "."
                ] if required else []
    return _block_problems(cfg[key], rules, key, required=required)


def _abx_problems(cfg: Mapping[str, Any]) -> List[str]:
    problems = _named_block(cfg, "test", ABX_TEST_KEYS)
    problems += _named_block(cfg, "trial", ABX_TRIAL_KEYS, ["task"])
    problems += _named_block(cfg, "experiment", ABX_EXPERIMENT_KEYS)
    pairs = cfg.get("pairs")
    if not isinstance(pairs, list) or not pairs:
        return problems + ["`pairs:` must be a list with at least one pair, "
                           "like `- { a: ref, b: proc, name: my pair }`, but "
                           f"it is {_show(pairs)}."]
    for number, pair in enumerate(pairs, start=1):
        problems += _block_problems(pair, ABX_PAIR_KEYS, f"pairs, pair {number}")
    return problems


def _schedule_key_problems(experiment: Any) -> List[str]:
    """Unknown keys and bad names in an ``experiment:`` list."""
    problems = []
    if not _is_list(experiment):
        return problems
    for number, entry in enumerate(experiment, start=1):
        where = f"experiment, block {number}"
        if not isinstance(entry, dict):
            continue
        problems += [_unknown_key(where, key, ["block"])
                     for key in entry if key != "block"]
        items = entry.get("block")
        for item in items if isinstance(items, list) else []:
            if isinstance(item, dict):
                problems += _block_problems(item, BLOCK_ITEM_KEYS, where)
    for where, section in _sections(experiment):
        problems += _block_problems(section, SECTION_KEYS, where)
    return problems


def _mushra_problems(cfg: Mapping[str, Any]) -> List[str]:
    problems = schedule_problems(cfg.get("experiment"))
    problems += _schedule_key_problems(cfg.get("experiment"))
    problems += attribute_problems(cfg)
    attributes = cfg.get("attributes")
    if isinstance(attributes, dict):
        for name, attribute in attributes.items():
            if isinstance(attribute, dict):
                problems += [
                    _unknown_key(f"attributes, {name!r}", key, ATTRIBUTE_KEYS)
                    for key in attribute if key not in ATTRIBUTE_KEYS]
    return problems


def _question_key_problems(questions: Any, where: str) -> List[str]:
    """Unknown keys and missing prompts in one list of rating scales."""
    problems = []
    for number, question in enumerate(
            questions if isinstance(questions, list) else [], start=1):
        if not isinstance(question, dict):
            continue
        place = f"{where}, entry {number}"
        if question.get("id") is not None:
            place += f" ({str(question['id'])!r})"
        problems += [_unknown_key(place, key, QUESTION_KEYS)
                     for key in question if key not in QUESTION_KEYS]
        if "prompt" not in question:
            problems.append(f"{_name(place, 'prompt')} is missing.")
    return problems


def _scale_test_problems(cfg: Mapping[str, Any]) -> List[str]:
    problems = _named_block(cfg, "trial", SCALE_TEST_TRIAL_KEYS, ["task"])
    problems += schedule_problems(cfg.get("experiment"))
    problems += _schedule_key_problems(cfg.get("experiment"))

    questions = cfg.get("questions")
    own = cfg.get("per_stimulus_questions")
    stimuli = shown_stimuli(cfg.get("experiment"))
    if questions is not None:
        problems += question_problems(questions)
        problems += _question_key_problems(questions, "questions")
    problems += per_stimulus_problems(own, stimuli)
    own = own if isinstance(own, dict) else {}
    for stimulus, entries in own.items():
        problems += _question_key_problems(
            entries, f"per_stimulus_questions: {stimulus}")
    if not questions and not isinstance(questions, dict):
        without = [str(stimulus) for stimulus in stimuli
                   if str(stimulus) not in {str(name) for name in own}]
        if without:
            problems.append(
                "`questions:` is missing or empty, so there is no question "
                f"for {', '.join(dict.fromkeys(without))}.")
    return problems


def _staircase_problems(cfg: Mapping[str, Any]) -> List[str]:
    problems = _named_block(cfg, "test", NAFC_TEST_KEYS)
    problems += _named_block(
        cfg, "trial", STAIRCASE_TRIAL_KEYS, ["task", "standard", "levels"])
    problems += _named_block(cfg, "staircase", STAIRCASE_KEYS)
    rule = cfg.get("staircase")
    trial = cfg.get("trial")
    levels = trial.get("levels") if isinstance(trial, dict) else None
    start = _as_whole(rule.get("start_index", 0)) \
        if isinstance(rule, dict) else None
    if isinstance(levels, list) and levels and start is not None \
            and not -len(levels) <= start < len(levels):
        problems.append(
            f"`staircase: start_index` must be from 0 to {len(levels) - 1} "
            f"(-1 is the last level), because `trial: levels` has "
            f"{len(levels)} entries, but it is {start}.")
    return problems
