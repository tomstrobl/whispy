"""Offscreen tests: N-AFC shuffles its buttons, and the results show that order.

With ``test.shuffle_choices: true`` (the default and the staircase config) the
correct interval must not sit at one fixed button, or every participant could
find the target by its position. ``choices`` in the results must be the order
of the buttons on screen, so the position of each answer can be analysed.
``shuffle_choices: false`` keeps the order of the screen's ``test`` list.
"""
import random

import pytest
import yaml

from whispy.ui import ExperimentHost, NAFC
from whispy.utils import read_config

N_BUILDS = 30


@pytest.fixture
def host(pump):
    h = ExperimentHost()
    pump()
    yield h
    if h.isVisible():
        h.close()
        pump()


@pytest.fixture
def build_nafc(host, pump, configs, stub_handler_cls):
    """Build one N-AFC trial in the shared host and give back the trial."""

    def _build(screen, config=None):
        ids = sorted({str(i) for i in screen["test"]})
        handler = stub_handler_cls(ids)
        nafc = NAFC(screen=dict(screen), stimuli_handler=handler,
                    n_afc_config=str(config or configs / "staircase_n_afc.yml"),
                    blocking=False, parent=host)
        pump()
        # Many trials are built in one test: only the newest may own the keys.
        nafc._remove_key_handling()
        return nafc, handler

    return _build


def _config_with_shuffle(configs, tmp_path, shuffle):
    cfg = read_config(str(configs / "staircase_n_afc.yml"))
    cfg["test"]["shuffle_choices"] = shuffle
    path = tmp_path / "n_afc.yml"
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    return path


def test_staircase_config_shuffles_choices(configs):
    cfg = read_config(str(configs / "staircase_n_afc.yml"))
    assert cfg["test"]["shuffle_choices"] is True


def test_correct_interval_moves_between_positions(build_nafc, nafc_screen):
    random.seed(1234)
    positions = []
    for _ in range(N_BUILDS):
        nafc, _ = build_nafc(nafc_screen)
        assert sorted(nafc._choices) == sorted(nafc_screen["test"])
        positions.append(nafc._choices.index(nafc_screen["correct"]))

    # every position is used, not only one
    assert set(positions) == set(range(len(nafc_screen["test"])))


def test_button_order_varies_between_trials(build_nafc):
    screen = {"test": ["a", "b", "c", "d"], "correct": "c"}
    random.seed(99)
    orders = {tuple(build_nafc(screen)[0]._choices) for _ in range(N_BUILDS)}
    assert len(orders) > 1


def test_results_choices_are_the_shown_button_order(build_nafc):
    screen = {"test": ["a", "b", "c", "d"], "correct": "c"}
    random.seed(7)
    for _ in range(N_BUILDS):
        nafc, handler = build_nafc(screen)
        # click every button from left to right, as the participant sees them
        for button in nafc._choice_buttons:
            button.click()
        labels = [b.text() for b in nafc._choice_buttons]
        assert labels == [str(i) for i in range(1, len(screen["test"]) + 1)]

        row = nafc.get_results().iloc[0]
        assert list(row["choices"]) == handler.plays
        # the last button clicked is the selection
        assert row["selected"] == handler.plays[-1]
        assert row["correct_bool"] == (handler.plays[-1] == "c")


def test_shuffle_off_keeps_the_screen_order(build_nafc, configs, tmp_path):
    config = _config_with_shuffle(configs, tmp_path, False)
    screen = {"test": ["a", "b", "c", "d"], "correct": "c"}
    random.seed(1234)
    for _ in range(N_BUILDS):
        nafc, handler = build_nafc(screen, config)
        for button in nafc._choice_buttons:
            button.click()
        assert nafc._choices == screen["test"]
        assert handler.plays == screen["test"]
        assert list(nafc.get_results().iloc[0]["choices"]) == screen["test"]
