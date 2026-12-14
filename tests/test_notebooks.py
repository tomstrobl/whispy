"""Static checks of the example notebooks (they are read, not run).

A full experiment must find a bad config or a bad stimulus set before the
participant sees anything: every cell that can fail on the config runs before
the cell that opens the shared experiment window.
"""
import json
from pathlib import Path

import pytest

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


def code_cells(path):
    with open(path, encoding="utf-8") as file:
        cells = json.load(file)["cells"]
    return ["".join(cell["source"]) for cell in cells
            if cell["cell_type"] == "code"]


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

    # no cell before the window needs it, so an error there shows its own message
    for cell in cells[:window]:
        assert "host" not in cell
    # and the screens for the participant come after it, in this order
    order = [first_cell_with(cells, text) for text in (
        "InfoWindow(welcome['message']", "Questionnaire(questionnaire=",
        "parent=host,\n", "InfoWindow(thanks['message']")]
    assert order == sorted(order) and order[0] == window
    assert len(set(order)) == 4


@pytest.mark.parametrize("path", FULL_EXPERIMENTS, ids=lambda path: path.name)
def test_a_full_experiment_follows_the_output_key(path):
    for cell in code_cells(path):
        assert "SoundDevice(" not in cell
