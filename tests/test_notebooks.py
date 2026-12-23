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

    before = ["check_stimuli(config_path, stimuli_dir, strict=True)",
              "build_stimuli_handler(config_path, stimuli_dir"]
    for text in before + BUILT_FROM_THE_CONFIG[path.name]:
        assert first_cell_with(cells, text) < window, text
    # the stimuli are checked before they are loaded
    setup = cells[first_cell_with(cells, before[0])]
    assert setup.index(before[0]) < setup.index(before[1])
    # every questionnaire shown in the window is checked before it opens
    shown = [cell.split("Questionnaire(questionnaire=")[1].split(",")[0]
             for cell in cells[window:] if "Questionnaire(questionnaire=" in cell]
    assert shown
    for config in shown:
        assert first_cell_with(cells, f"check_questionnaire({config})") < window
    # and so is the participant id window
    assert first_cell_with(
        cells, "check_participant_id(participant_id_config)") < window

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
    "# run_staircase opens the window later",
    "sim = whispy.simulate_staircase(cfg, seed=0)",
    "screens = whispy.abx_screens(cfg)",
    "staircase = whispy.Staircase.from_config(cfg)",
])
def test_a_setup_line_is_not_a_window_call(text):
    assert window_calls(text) == []
