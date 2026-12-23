"""Every result column of one MUSHRA and one ScaleTest screen, value by value.

The other UI tests check the row count and a few columns. These tests drive
one screen of each UI headless through its gates and compare every column
that ``CLAUDE.md`` lists under "Result shapes" with what the screen showed,
so a column that holds a wrong value (a missing ``rt``, ``scale_max`` given
the minimum) fails here.
"""
from PyQt6.QtCore import QPointF
import pytest

from whispy import mushra_screens
from whispy.ui import DragAndDropMUSHRA, ScaleTest
from whispy.utils import read_config

from conftest import drag_tile

META = {"block": 2, "section": 3, "trial_id": 7, "block_name": "b2",
        "section_name": "s3"}

# Each question differs from the others in every recorded field, and each
# one's minimum differs from its maximum, so a column that took its value
# from the wrong field or the wrong question cannot pass.
QUESTIONS = [
    {"id": "roughness", "prompt": "How **rough**?", "scale_type": "likert",
     "interaction_method": "buttons", "scale_range": [1, 7]},
    {"id": "brightness", "prompt": "How **bright**?",
     "scale_type": "continuous", "interaction_method": "slider",
     "scale_range": [0, 100]},
    {"id": "sharpness", "prompt": "Softer or sharper?",
     "scale_type": "bipolar", "interaction_method": "bipolar_slider",
     "scale_range": [-5, 5]},
]
ANSWERS = {"roughness": 6, "brightness": 37, "sharpness": -2}

# How long the participant "took": the start time is moved back by this.
ELAPSED = 1.5


def test_scale_test_result_columns(pump, configs, stub_handler_cls):
    handler = stub_handler_cls(["stim"])
    screen = {"stimulus": "stim", "questions": QUESTIONS,
              "progress": {"current": 1, "total": 4}, **META}
    scale = ScaleTest(screen=screen, stimuli_handler=handler,
                      scale_test_config=str(configs / "scale_testing.yml"),
                      blocking=False)
    pump()
    scale._on_play_clicked()
    for spec in scale._questions:
        if spec.interaction == "buttons":
            scale._on_scale_button_clicked(spec, ANSWERS[spec.qid])
        else:
            scale._on_slider_changed(spec, ANSWERS[spec.qid])
    scale._start_time -= ELAPSED
    scale._on_submit_clicked()
    pump()
    results = scale.get_results(None)
    scale._allow_close = True
    scale.close()

    assert list(results.columns) == [
        "block", "section", "trial_id", "block_name", "section_name",
        "stimulus", "question", "prompt", "scale_type", "interaction_method",
        "scale_min", "scale_max", "answer", "rt"]
    assert len(results) == len(QUESTIONS)
    for row, question in zip(results.to_dict("records"), QUESTIONS):
        assert {key: row[key] for key in META} == META
        assert row["stimulus"] == "stim"
        assert row["question"] == question["id"]
        assert row["prompt"] == question["prompt"]
        assert row["scale_type"] == question["scale_type"]
        assert row["interaction_method"] == question["interaction_method"]
        assert row["scale_min"] == question["scale_range"][0]
        assert row["scale_max"] == question["scale_range"][1]
        assert row["answer"] == ANSWERS[question["id"]]
        assert row["rt"] == pytest.approx(ELAPSED, abs=0.5)


def test_mushra_result_columns(pump, configs, stub_handler_cls):
    cfg = read_config(str(configs / "drag_and_drop_mushra.yml"))
    screen = mushra_screens(cfg)[0]
    assert "progress" in screen
    handler = stub_handler_cls(list(cfg["SoundDevice"]))
    mushra = DragAndDropMUSHRA(screen=screen, stimuli_handler=handler,
                               drag_and_drop_mushra=cfg, blocking=False)
    pump()
    view = mushra.drag_area.view
    for name in list(view._tiles):  # the listen-to-all gate, no debug
        view._on_tile_pressed(name, QPointF())
    assert view.all_tiles_activated_once()
    # Tile i (stimulus test[i - 1]) is dropped at a value of its own, so a
    # rating written to the wrong stimulus fails too.
    scale = view._values
    targets = {}
    for index, stimulus in enumerate(screen["test"]):
        value = scale[0] if index % 2 else scale[-1]
        targets[stimulus] = value
        center = view._value_to_center_x(value, view._scene.sceneRect().width())
        drag_tile(view, str(index + 1), x=center - view._button_size / 2)
    mushra._start_time -= ELAPSED
    mushra._on_continue_clicked()
    pump()
    results = mushra.get_results(None)
    mushra._allow_close = True
    mushra.close()

    meta = {key: value for key, value in screen.items() if key != "progress"}
    assert set(results.columns) == set(meta) | {"rating", "rt"}
    assert sorted(results["test"]) == sorted(screen["test"])
    for row in results.to_dict("records"):
        for key, value in meta.items():
            if key != "test":
                assert row[key] == value, key
        assert row["rating"] == pytest.approx(targets[row["test"]])
        assert isinstance(row["rt"], float)
        assert row["rt"] == pytest.approx(ELAPSED, abs=0.5)


def test_mushra_results_before_continue_have_an_empty_rt(
        pump, configs, stub_handler_cls):
    """As in the other tests, e.g. for a window that was closed early."""
    cfg = read_config(str(configs / "drag_and_drop_mushra.yml"))
    screen = mushra_screens(cfg)[0]
    n_tests = len(screen["test"])
    handler = stub_handler_cls(list(cfg["SoundDevice"]))
    mushra = DragAndDropMUSHRA(screen=screen, stimuli_handler=handler,
                               drag_and_drop_mushra=cfg, blocking=False)
    pump()
    view = mushra.drag_area.view
    center = view._value_to_center_x(
        view._values[-1], view._scene.sceneRect().width())
    drag_tile(view, "1", x=center - view._button_size / 2)

    results = mushra.get_results()
    assert list(results["test"]) == list(screen["test"])
    assert results["attribute"].eq(screen["attribute"]).all()
    assert results["rating"][0] == pytest.approx(view._values[-1])
    assert results["rt"].isna().all()

    mushra._debug = True  # opens the gate of Continue
    mushra._on_continue_clicked()
    results = mushra.get_results(results)  # added to the earlier rows
    assert len(results) == 2 * n_tests
    assert results["rt"][:n_tests].isna().all()
    assert results["rt"][n_tests:].notna().all()
    mushra._allow_close = True
    mushra.close()
