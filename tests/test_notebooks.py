"""Static checks of the example notebooks (they are read, not run).

A full experiment must find a bad config or a bad stimulus set before the
participant sees anything: every cell that can fail on the config runs before
the cell that opens the shared experiment window.
"""
import ast
import json
import re
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QWidget

import whispy.runners
import whispy.ui
import whispy.utils

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
NOTEBOOKS = sorted(EXAMPLES.glob("*.ipynb"))
FULL_EXPERIMENTS = sorted(EXAMPLES.glob("full_experiment_*.ipynb"))
# the name of each test in `whispy.check_experiment`
TEST_NAMES = {
    "abx": "abx",
    "drag_and_drop_mushra": "mushra",
    "scale_testing": "scale_test",
    "staircase_n_afc": "staircase",
}
# what each full experiment builds from its config before the run
BUILT_FROM_THE_CONFIG = {
    "full_experiment_abx.ipynb": ["whispy.abx_screens("],
    "full_experiment_drag_and_drop_mushra.ipynb": ["whispy.mushra_screens("],
    "full_experiment_scale_testing.ipynb": ["whispy.scale_test_screens("],
    "full_experiment_staircase_n_afc.ipynb": [
        "whispy.Staircase.from_config(", "whispy.simulate_staircase("],
}
# the window classes that `whispy.ui` exports; a plain function there (such
# as `check_questionnaire`) opens no window
WINDOW_CLASSES = [
    name for name in whispy.ui.__all__
    if isinstance(getattr(whispy.ui, name), type)
    and issubclass(getattr(whispy.ui, name), QWidget)]
# a call that opens a window or shows a screen: every UI window class, every
# run function and `Staircase.run`
OPENS_A_WINDOW = re.compile(r"\b(?:{})\s*\(|\.run\s*\(".format(
    "|".join(WINDOW_CLASSES + whispy.runners.__all__)))

# a line that imports something
IMPORT = re.compile(r"^\s*(?:import|from)\s.*", re.MULTILINE)


def code_cells(path):
    with open(path, encoding="utf-8") as file:
        cells = json.load(file)["cells"]
    return ["".join(cell["source"]) for cell in cells
            if cell["cell_type"] == "code"]


def window_calls(cell):
    """Return the calls in a code cell that open a window or show a screen."""
    return OPENS_A_WINDOW.findall(cell)


def window_calls_before(cells, window):
    """Return the window calls in the cells above the cell `window`."""
    return [call for cell in cells[:window] for call in window_calls(cell)]


def check_call(cell):
    """Return the arguments of `whispy.check_experiment(...)` as source texts.

    The positional arguments are under 0, 1, 2; the others under their name.
    """
    calls = [node for node in ast.walk(ast.parse(cell))
             if isinstance(node, ast.Call)
             and ast.unparse(node.func) == "whispy.check_experiment"]
    assert len(calls) == 1
    arguments = dict(enumerate(ast.unparse(arg) for arg in calls[0].args))
    arguments.update((keyword.arg, ast.unparse(keyword.value))
                     for keyword in calls[0].keywords)
    return arguments


def first_cell_with(cells, text):
    matches = [index for index, cell in enumerate(cells) if text in cell]
    assert matches, f"no code cell contains {text!r}"
    return matches[0]


def test_there_is_a_full_experiment_for_each_test():
    assert [path.name for path in FULL_EXPERIMENTS] == sorted(
        BUILT_FROM_THE_CONFIG)


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda path: path.name)
def test_notebooks_are_committed_without_outputs(path):
    with open(path, encoding="utf-8") as file:
        cells = json.load(file)["cells"]
    for cell in cells:
        if cell["cell_type"] == "code":
            assert cell["outputs"] == []
            assert cell["execution_count"] is None


@pytest.mark.parametrize("path", FULL_EXPERIMENTS, ids=lambda path: path.name)
def test_a_full_experiment_checks_everything_before_it_opens_the_window(path):
    cells = code_cells(path)
    window = first_cell_with(cells, "ExperimentHost()")

    check = "whispy.check_experiment("
    handler = "build_stimuli_handler(config_path, stimuli_dir"
    for text in [check, handler] + BUILT_FROM_THE_CONFIG[path.name]:
        assert first_cell_with(cells, text) < window, text
    # the setup cell, the first one, checks the files before it loads them
    setup = cells[0]
    assert setup.index(check) < setup.index("cfg = read_config(config_path)")
    assert setup.index(check) < setup.index(handler)

    # the check knows every config that the notebook reads later
    test = TEST_NAMES[path.stem.removeprefix("full_experiment_")]
    assert check_call(setup) == {
        0: repr(test), 1: "config_path", 2: "stimuli_dir",
        "info_screens": "[welcome_config, thanks_config]",
        "participant_id": "participant_id_config",
        "questionnaires": "[consent_config]"}
    checked = {"config_path", "welcome_config", "thanks_config",
               "participant_id_config", "consent_config"}
    named = set(re.findall(r"\b(\w+) = Path\([^\n]*\.yml'\)?", setup))
    assert named == checked
    for cell in cells[1:]:
        assert ".yml'" not in cell
        assert set(re.findall(r"read_config\((\w+)\)", cell)) <= checked
    # every questionnaire shown in the window is one that is checked
    shown = [cell.split("Questionnaire(questionnaire=")[1].split(",")[0]
             for cell in cells[window:] if "Questionnaire(questionnaire=" in cell]
    assert shown and set(shown) <= {"consent_config"}

    # no cell before the window needs it or opens a window of its own, so an
    # error there shows its own message and no window is left open
    for cell in cells[:window]:
        assert "host" not in cell
    assert window_calls_before(cells, window) == []
    # and the screens for the participant come after it, in this order
    order = [first_cell_with(cells, text) for text in (
        "InfoWindow(welcome['message']",
        "ParticipantID(participant_id_config=participant_id_config",
        "Questionnaire(questionnaire=",
        "parent=host,\n", "InfoWindow(thanks['message']")]
    assert order == sorted(order) and order[0] == window
    assert len(set(order)) == 5


@pytest.mark.parametrize("name", sorted(TEST_NAMES))
def test_a_building_block_checks_the_config_in_its_setup_cell(name):
    cells = code_cells(EXAMPLES / f"building_block_{name}.ipynb")
    assert check_call(cells[0]) == {
        0: repr(TEST_NAMES[name]), 1: "config_path", 2: "stimuli_dir"}
    assert cells[0].index("whispy.check_experiment(") < cells[0].index(
        "build_stimuli_handler(config_path")
    assert window_calls(cells[0]) == []


@pytest.mark.parametrize("name, check", [
    ("questionnaire", "check_questionnaire(config_path)"),
    ("participant_id", "check_participant_id("),
    ("welcome_and_thanks", "check_info_screen(welcome_config)"),
    ("welcome_and_thanks", "check_info_screen(thanks_config)"),
])
def test_a_building_block_without_a_test_checks_its_config(name, check):
    cells = code_cells(EXAMPLES / f"building_block_{name}.ipynb")
    code = "\n".join(cells)
    first_window = OPENS_A_WINDOW.search(code)
    assert code.index(check) < first_window.start()


@pytest.mark.parametrize("path", FULL_EXPERIMENTS, ids=lambda path: path.name)
def test_a_full_experiment_imports_everything_in_the_setup_cell(path):
    # a failing import must stop the notebook before the participant arrives
    setup, *later = code_cells(path)
    assert IMPORT.search(setup)
    for cell in later:
        assert IMPORT.findall(cell) == []
    # and the setup cell imports each name that the notebook uses, only once
    names = [alias.asname or alias.name for node in ast.walk(ast.parse(setup))
             if isinstance(node, (ast.Import, ast.ImportFrom))
             for alias in node.names]
    assert len(names) == len(set(names))
    used = {node.id for cell in code_cells(path)
            for node in ast.walk(ast.parse(cell)) if isinstance(node, ast.Name)}
    assert set(names) <= used
    public = set(whispy.ui.__all__) | set(whispy.utils.__all__)
    assert used & public <= set(names)


@pytest.mark.parametrize("path", FULL_EXPERIMENTS, ids=lambda path: path.name)
def test_a_full_experiment_follows_the_output_key(path):
    for cell in code_cells(path):
        assert "SoundDevice(" not in cell


@pytest.mark.parametrize("call", [
    'InfoWindow("Please wait")',
    "Questionnaire(questionnaire=consent)",
    "ParticipantID()",
    "ExperimentHost()",
    "whispy.run_abx(screens, handler, cfg)",
    "results = whispy.run_mushra(screens, handler, cfg)",
    "whispy.run_scale_test(screens, handler, cfg)",
    "whispy.run_staircase(staircase, handler, cfg)",
    "staircase.run(run_trial)",
    "NAFC(screen, handler, cfg)",
])
@pytest.mark.parametrize("path", FULL_EXPERIMENTS, ids=lambda path: path.name)
def test_a_window_above_the_welcome_cell_is_found(path, call):
    cells = code_cells(path)
    window = first_cell_with(cells, "ExperimentHost()")
    assert window_calls_before(cells, window) == []

    # an in-memory copy with one more cell above the welcome cell
    cells.insert(1, "# a note for the participant\n" + call + "\n")
    assert window_calls_before(cells, window + 1) != []


@pytest.mark.parametrize("text", [
    "from whispy.ui import ExperimentHost, InfoWindow",
    "check_participant_id(participant_id_config)",
    "whispy.check_experiment('abx', config_path, stimuli_dir)",
    "check_info_screen(welcome_config)",
    "# run_staircase opens the window later",
    "sim = whispy.simulate_staircase(cfg, seed=0)",
    "screens = whispy.abx_screens(cfg)",
    "staircase = whispy.Staircase.from_config(cfg)",
])
def test_a_setup_line_is_not_a_window_call(text):
    assert window_calls(text) == []
