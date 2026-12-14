"""A stimulus or question id that is on one screen twice keeps its own answer.

MUSHRA: a stimulus repeated in one section (``test: [2, 3, 2]``, e.g. for a
consistency check) gets one row per tile, each with the rating of its tile.
ScaleTest: two questions with one ``id`` would share one answer, so they are
refused with a ``ValueError`` that names the id, at load time in
``scale_test_screens`` and again when the window is built.
"""
import copy

import pytest

import whispy
from whispy import scale_test_screens
from whispy.ui import DragAndDropMUSHRA, ScaleTest
from whispy.utils import read_config

META = {"block": 1, "section": 1, "trial_id": 1, "block_name": "b",
        "section_name": "s"}


# -------------------------------------------------------------------- MUSHRA
def _rate_mushra(configs, stub_handler_cls, pump, reference, test):
    """Build a MUSHRA screen, put every tile at its own x, return the rows."""
    cfg = read_config(str(configs / "drag_and_drop_mushra.yml"))
    block = copy.deepcopy(cfg["experiment"][0]["block"][:2])
    block[1]["section"].update(reference=reference, test=test)
    cfg["experiment"] = [{"block": block}]
    screen = whispy.mushra_screens(cfg, randomize_conditions=False)[0]
    assert screen["test"] == test
    handler = stub_handler_cls([reference] + list(test))
    mushra = DragAndDropMUSHRA(screen=screen, stimuli_handler=handler,
                               drag_and_drop_mushra=cfg, blocking=False,
                               debug=True)
    pump()
    view = mushra.drag_area.view
    rect = view._scene.sceneRect()
    for index in range(len(test)):
        tile = view._tiles[str(index + 1)]
        tile.setPos(rect.left() + rect.width() * (index + 1) / (len(test) + 2),
                    tile.y())
    by_tile = view.get_values()
    mushra._on_continue_clicked()  # debug=True bypasses the listen-to-all rule
    pump()
    results = mushra.get_results(None)
    mushra._allow_close = True
    mushra.close()
    expected = [(stimulus, by_tile[str(index + 1)])
                for index, stimulus in enumerate(test)]
    columns = [key for key in screen if key != "progress"] + ["rating", "rt"]
    return results, expected, columns


def _rows(results):
    return [(t, round(float(r), 6))
            for t, r in zip(results["test"], results["rating"])]


def _rounded(expected):
    return [(t, round(r, 6)) for t, r in expected]


def test_mushra_repeated_stimulus_keeps_the_rating_of_each_tile(
        configs, stub_handler_cls, pump):
    results, expected, _ = _rate_mushra(
        configs, stub_handler_cls, pump, reference=1, test=[2, 3, 2])
    rows = _rows(results)
    assert rows == _rounded(expected)
    # the two tiles of stimulus 2 were put at different places
    assert rows[0][1] != rows[2][1]


def test_mushra_hidden_reference_keeps_one_row_per_tile(
        configs, stub_handler_cls, pump):
    results, expected, _ = _rate_mushra(
        configs, stub_handler_cls, pump, reference=1, test=[1, 2, 3])
    assert _rows(results) == _rounded(expected)


def test_mushra_result_columns_do_not_change(configs, stub_handler_cls, pump):
    results, _, columns = _rate_mushra(
        configs, stub_handler_cls, pump, reference=1, test=[2, 3, 2])
    # every screen key except `progress`, then `rating` and `rt`
    assert list(results.columns) == columns
    assert "test" in columns and "progress" not in columns


# ----------------------------------------------------------------- ScaleTest
QUALITY = {"id": "quality", "prompt": "Overall quality",
           "interaction_method": "buttons", "scale_range": [1, 5]}


def _scale_config(configs, questions):
    cfg = copy.deepcopy(read_config(str(configs / "scale_testing.yml")))
    cfg["questions"] = questions
    return cfg


@pytest.mark.parametrize("questions, repeated", [
    ([QUALITY, dict(QUALITY, prompt="Loudness")], "quality"),
    # a question without `id` is called q<n> after its position
    ([{"prompt": "First"}, {"id": "q1", "prompt": "Second"}], "q1"),
])
def test_scale_window_refuses_a_repeated_question_id(
        configs, stub_handler_cls, questions, repeated):
    cfg = _scale_config(configs, questions)
    with pytest.raises(ValueError, match=f"'{repeated}'"):
        ScaleTest(screen={"stimulus": 1, **META},
                  stimuli_handler=stub_handler_cls([1]),
                  scale_test_config=cfg, blocking=False)


def test_scale_window_refuses_a_repeated_id_in_the_screen_questions(
        configs, stub_handler_cls):
    cfg = _scale_config(configs, [QUALITY])
    screen = {"stimulus": 1, "questions": [QUALITY, QUALITY], **META}
    with pytest.raises(ValueError, match="'quality'"):
        ScaleTest(screen=screen, stimuli_handler=stub_handler_cls([1]),
                  scale_test_config=cfg, blocking=False)


def test_scale_window_keeps_distinct_question_ids(
        configs, stub_handler_cls, pump):
    cfg = _scale_config(configs, [QUALITY, dict(QUALITY, id="loudness")])
    window = ScaleTest(screen={"stimulus": 1, **META},
                       stimuli_handler=stub_handler_cls([1]),
                       scale_test_config=cfg, blocking=False, debug=True)
    pump()
    assert [q.qid for q in window._questions] == ["quality", "loudness"]
    window._remove_key_handling()
    window.close()


def test_scale_screens_refuse_a_repeated_question_id_at_load_time(configs):
    cfg = _scale_config(configs, [QUALITY, dict(QUALITY, prompt="Loudness")])
    with pytest.raises(ValueError, match="`questions`.*'quality'"):
        scale_test_screens(cfg)


def test_scale_screens_refuse_a_repeated_id_in_per_stimulus_questions(configs):
    cfg = _scale_config(configs, [QUALITY])
    stimulus = cfg["experiment"][0]["block"][1]["section"]["test"][0]
    cfg["per_stimulus_questions"] = {stimulus: [QUALITY, QUALITY]}
    with pytest.raises(ValueError,
                       match=f"per_stimulus_questions: {stimulus}.*'quality'"):
        scale_test_screens(cfg)
