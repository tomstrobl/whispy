"""The key tables of `whispy/utils/config_checks.py` match the source code.

`check_experiment` refuses a key that is not in the tables, so a key that the
code reads must be there, and a key that no code reads must not. These tests
read the source of whispy (they do not run it) and collect every key that is
read with `x["key"]`, `x.get("key")` or `"key" in x`.

If a test here fails after you added a config key: add the key and its rule to
the table of its block in `config_checks.py`. If it fails because of a new
variable name, add that name to `READS`: with the tables of the block it holds,
or with `NOT_CONFIG`.
"""
import ast
import inspect
import json
from pathlib import Path

import pytest

import whispy
from whispy.utils import config_checks as checks
from whispy.utils import read_config

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "whispy"

NOT_CONFIG = None
TOP = {block: None for blocks, _ in checks.TESTS.values() for block in blocks}
TOP["questionnaire"] = None
DESIGN = checks.DESIGN_KEYS

# file -> the variable that is read -> the tables of the block that it holds
READS = {
    "experiment_scheduler.py": {
        "b": [checks.BLOCK_ITEM_KEYS],
        "block[s_idx]": [checks.BLOCK_ITEM_KEYS],
        "section": [checks.SECTION_KEYS],
        "experiment": [TOP],
        "experiment[b_idx]": [{"block": None}],
        "experimental_course[-1]": NOT_CONFIG,  # a screen dict
    },
    "interfaces/factory.py": {"cfg": [TOP]},
    "interfaces/stimuli_handlers.py": {
        "cfg": [TOP, checks.OSC_KEYS],
        "entry": [checks.OSC_ENTRY_KEYS],
        "self.stimuli": [TOP],
        "sound": NOT_CONFIG,  # a loaded one
    },
    "runners.py": {
        "config": [TOP],
        "ui": [DESIGN, checks.MUSHRA_UI_KEYS],
        "screen": NOT_CONFIG,
        "window.get_results()": NOT_CONFIG,
        "row": NOT_CONFIG,  # of the results
    },
    "screens.py": {
        "cfg": [TOP],
        "cfg.get('test') or {}": [checks.NAFC_TEST_KEYS],
        "experiment": [checks.ABX_EXPERIMENT_KEYS],
        "pair": [checks.ABX_PAIR_KEYS],
        "trial": [checks.ABX_TRIAL_KEYS, checks.SCALE_TEST_TRIAL_KEYS,
                  checks.STAIRCASE_TRIAL_KEYS],
        "scheduled": NOT_CONFIG,
        "section_screen": NOT_CONFIG,
    },
    "staircase.py": {
        "cfg": [TOP],
        "cfg.get('test') or {}": [checks.NAFC_TEST_KEYS],
        "cfg['trial']": [checks.STAIRCASE_TRIAL_KEYS],
        "trial": [checks.STAIRCASE_TRIAL_KEYS],
        "kwargs": [checks.STAIRCASE_KEYS],
        "r": NOT_CONFIG,
        "screen": NOT_CONFIG,
    },
    "ui/abx.py": {
        "cfg": [TOP],
        "ui": [DESIGN, checks.ABX_UI_KEYS],
        "self._ui_cfg": [DESIGN, checks.ABX_UI_KEYS],
        "self._test_cfg": [checks.ABX_TEST_KEYS],
        "self.screen": NOT_CONFIG,
        "spec": NOT_CONFIG,
    },
    "ui/base.py": {
        "load_design()": [DESIGN],
        "os.environ": NOT_CONFIG,
        "progress": NOT_CONFIG,
        "trial": NOT_CONFIG,  # a screen dict
    },
    "ui/drag_and_drop_mushra.py": {
        "combined": [TOP],
        "drag_and_drop_mushra": [DESIGN, checks.MUSHRA_UI_KEYS],
        "attributes[screen['attribute']]": [checks.ATTRIBUTE_KEYS],
        "screen": NOT_CONFIG,
        "self.screen": NOT_CONFIG,
    },
    "ui/experiment_host.py": {"cfg": [DESIGN]},
    "ui/info_window.py": {"design": [DESIGN]},
    "ui/n_afc.py": {
        "cfg": [TOP],
        "ui": [DESIGN, checks.NAFC_UI_KEYS],
        "self._ui_cfg": [DESIGN, checks.NAFC_UI_KEYS],
        "self._test_cfg": [checks.NAFC_TEST_KEYS],
        "self.screen": NOT_CONFIG,
        "entry": NOT_CONFIG,
    },
    "ui/participant_id.py": {
        "cfg": [TOP],
        "ui": [DESIGN, checks.PARTICIPANT_ID_UI_KEYS],
        "self._ui_cfg": [DESIGN, checks.PARTICIPANT_ID_UI_KEYS],
        "field": [checks.PARTICIPANT_ID_FIELD_KEYS],
    },
    "ui/questionnaire.py": {
        "cfg": [TOP],
        "ui_cfg": [DESIGN, checks.QUESTIONNAIRE_UI_KEYS],
        "self._ui_cfg": [DESIGN, checks.QUESTIONNAIRE_UI_KEYS],
        "section_cfg": [checks.QUESTIONNAIRE_SECTION_KEYS],
        "question_cfg": [checks.QUESTIONNAIRE_QUESTION_KEYS],
        "question_cfg_for_widget": [checks.QUESTIONNAIRE_QUESTION_KEYS],
        "self._other_cfg": [checks.OTHER_QUESTION_KEYS],
        "depends_on": [checks.DEPENDS_ON_KEYS],
        "value": [checks.DEPENDS_ON_KEYS],
        "text": NOT_CONFIG,
    },
    "ui/scale_testing.py": {
        "cfg": [TOP],
        "ui": [DESIGN, checks.SCALE_TEST_UI_KEYS],
        "self._ui_cfg": [DESIGN, checks.SCALE_TEST_UI_KEYS],
        "question": [checks.QUESTION_KEYS],
        "self.screen": NOT_CONFIG,
    },
    "utils/_question_ids.py": {"question": [checks.QUESTION_KEYS]},
    "utils/plotting.py": {
        "config": [TOP],
        "attr_config": [checks.ATTRIBUTE_KEYS],
        # columns of result tables, and the parts of a drawn plot
        **dict.fromkeys(
            ["box", "columns", "group", "group.columns", "names", "plot_df",
             "plot_df.columns", "summary_df"], NOT_CONFIG),
    },
    "utils/stimuli_checks.py": {
        "cfg": [TOP],
        "spec": [checks.SOUND_DEVICE_ENTRY_KEYS],
        "osc": [checks.OSC_KEYS],
        "entry": [checks.OSC_ENTRY_KEYS],
        "trial": [checks.STAIRCASE_TRIAL_KEYS],
        "pair": [checks.ABX_PAIR_KEYS],
        "block": [{"block": None}],
        "item": [checks.BLOCK_ITEM_KEYS],
        "section": [checks.SECTION_KEYS],
        "device": NOT_CONFIG,  # what sounddevice says about the output
    },
}
# these read result tables, not configs; config_checks.py holds the tables
NO_CONFIG_READ = {
    "utils/results.py", "utils/summaries.py", "utils/config_checks.py"}


def reads_in(source):
    """Return `(variable, key, line, is_direct)` for each key that is read."""
    tree = ast.parse(source)
    annotations = set()
    for node in ast.walk(tree):
        for name in ("annotation", "returns"):
            annotation = getattr(node, name, None)
            if annotation is not None:
                annotations |= {id(child) for child in ast.walk(annotation)}
    found = []
    for node in ast.walk(tree):
        if id(node) in annotations:
            continue
        direct = False
        if (isinstance(node, ast.Call) and node.args
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in ("get", "pop", "setdefault")):
            variable, key = node.func.value, node.args[0]
        elif (isinstance(node, ast.Subscript)
                and isinstance(node.ctx, ast.Load)):
            variable, key, direct = node.value, node.slice, True
        elif (isinstance(node, ast.Compare)
                and isinstance(node.ops[0], (ast.In, ast.NotIn))):
            variable, key = node.comparators[0], node.left
        else:
            continue
        if isinstance(key, ast.Constant) and isinstance(key.value, str) \
                and not isinstance(variable, (ast.Tuple, ast.List, ast.Set)):
            found.append((ast.unparse(variable), key.value, node.lineno, direct))
    return found


SOURCES = {
    path.relative_to(PACKAGE).as_posix(): path.read_text(encoding="utf-8")
    for path in sorted(PACKAGE.rglob("*.py"))}


def keys_read(file, *variables, direct_only=False):
    return {key for variable, key, _, direct in reads_in(SOURCES[file])
            if variable in variables and (direct or not direct_only)}


def test_the_scan_finds_each_way_to_read_a_key():
    source = ("a = ui['one']\nb = ui.get('two', 3)\nc = 'three' in ui\n"
              "def f(x: Optional['ui']): ui['written'] = 1\n")
    assert [(variable, key, direct) for variable, key, _, direct
            in reads_in(source)] == [
        ("ui", "one", True), ("ui", "two", False), ("ui", "three", False)]


@pytest.mark.parametrize(
    "file", [name for name in SOURCES if name not in NO_CONFIG_READ])
def test_every_key_that_the_code_reads_is_known_to_the_check(file):
    known = READS.get(file, {})
    for variable, key, line, _ in reads_in(SOURCES[file]):
        place = f"whispy/{file}, line {line}: {variable}[{key!r}]"
        assert variable in known, (
            f"{place}: is `{variable}` a block of a config? Add it to READS.")
        tables = known[variable]
        if tables is not NOT_CONFIG:
            assert any(key in table for table in tables), (
                f"{place}: check_experiment refuses this key. Add it to its "
                "table in whispy/utils/config_checks.py.")


def test_every_table_key_is_read_by_the_code():
    # without this, a removed key would still be accepted and do nothing
    tables = {name: value for name, value in vars(checks).items()
              if name.endswith("_KEYS") and isinstance(value, dict)
              and name not in ("ALL_UI_KEYS",)}
    assert len(tables) > 20
    read = {}  # id of a table -> the keys that are read from it
    for file, variables in READS.items():
        for variable, held in variables.items():
            for table in held or []:
                read.setdefault(id(table), set()).update(
                    keys_read(file, variable))
    # the notebooks read the two keys of an info screen
    notebooks = "".join(
        "".join(cell["source"]) for path in (ROOT / "examples").glob("*.ipynb")
        for cell in json.loads(path.read_text(encoding="utf-8"))["cells"])
    for key in checks.INFO_SCREEN_UI_KEYS:
        assert f"welcome['{key}']" in notebooks \
            or f"welcome.get('{key}'" in notebooks
    read[id(checks.INFO_SCREEN_UI_KEYS)] = set(checks.INFO_SCREEN_UI_KEYS)
    # `Staircase.from_config` passes the whole block to the constructor
    parameters = inspect.signature(whispy.Staircase).parameters
    read[id(checks.STAIRCASE_KEYS)] = set(parameters)
    # the shared part of the `ui:` tables is read where each of them is
    for name in ("_PROGRESS_KEYS", "_SUBMIT_KEYS"):
        tables.pop(name)

    for name, table in tables.items():
        assert set(table) <= read.get(id(table), set()), name


def test_the_staircase_block_is_the_constructor_without_the_levels():
    parameters = inspect.signature(whispy.Staircase).parameters
    assert set(checks.STAIRCASE_KEYS) == set(parameters) - {
        "levels", "build_screen"}


def test_the_keys_that_a_window_reads_without_a_default_are_required():
    assert keys_read(
        "ui/drag_and_drop_mushra.py", "drag_and_drop_mushra",
        direct_only=True) == set(checks.MUSHRA_REQUIRED_UI_KEYS)
    # `enumerate` is read only after `"enumerate" in ui_cfg`
    assert keys_read(
        "ui/questionnaire.py", "ui_cfg", "self._ui_cfg",
        direct_only=True) - {"enumerate"} == set(
            checks.QUESTIONNAIRE_REQUIRED_UI_KEYS)
    # the other windows have a default for every key
    for file in ("abx", "n_afc", "scale_testing", "participant_id"):
        assert keys_read(f"ui/{file}.py", "ui", "self._ui_cfg",
                         direct_only=True) == set(), file


def test_every_key_of_design_yml_is_a_look_key():
    # a few look keys are not in the file: the code derives their default
    assert set(read_config(checks.DESIGN_FILE)) <= set(checks.DESIGN_KEYS)
