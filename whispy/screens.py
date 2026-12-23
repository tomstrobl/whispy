"""Build the screen dicts of an experiment from its config.

A *screen* is the dict that one test window shows: the stimulus ids of one
trial, the prompt, the metadata that is copied into the results, and the
``progress`` entry that drives the progress bar.

Each test has one function here:

- :func:`mushra_screens` builds the MUSHRA rating screens,
- :func:`abx_screens` builds the list of ABX trials,
- :func:`scale_test_screens` builds one screen per stimulus for scale testing,
- :func:`staircase_screen` builds the N-AFC trial for one staircase level
  (:meth:`whispy.Staircase.from_config` uses it as its default
  ``build_screen``).

This module has no GUI and no audio dependency.
"""
from __future__ import annotations

import random
from typing import Any, Dict, List, Union

from .experiment_scheduler import ExperimentScheduler
from .utils._question_ids import check_unique_question_ids
from .utils.config import read_config
from .utils.config_checks import (
    attribute_problems, per_stimulus_problems, question_problems)

__all__ = [
    'abx_screens', 'mushra_screens', 'scale_test_screens', 'staircase_screen']


def _block(config: Dict[str, Any], key: str, name: str) -> Dict[str, Any]:
    """Return the mapping under ``key``, or raise a clear load-time error."""
    value = config.get(key) if isinstance(config, dict) else None
    if not isinstance(value, dict):
        raise ValueError(
            f"{name} needs a `{key}:` block (a mapping) in the config.")
    return value


def _task(trial: Dict[str, Any], name: str) -> Any:
    """Return the prompt ``trial.task``, or raise if there is none."""
    task = trial.get('task')
    # an empty task would show a screen without a question
    if task is None or not str(task).strip():
        raise ValueError(
            f"{name} needs `trial.task` in the config: the text that the "
            f"participant sees, but it is {'missing' if 'task' not in trial else 'empty'}.")
    return task


def _raise_if(problems: List[str], name: str) -> None:
    """Raise one ``ValueError`` that lists the problems of a config."""
    if problems:
        raise ValueError(
            f"{name} found {len(problems)} problem(s) in the config:\n"
            + "\n".join(f"- {problem}" for problem in problems))


def _plain(value: Any) -> Any:
    """Turn a NumPy scalar into the matching Python value."""
    # the scheduler returns NumPy scalars when it shuffles the conditions
    if type(value).__module__ == 'numpy' and hasattr(value, 'item'):
        return value.item()
    return value


def mushra_screens(
        config: Union[str, Dict[str, Any]],
        **scheduler_options: Any) -> List[Dict[str, Any]]:
    """Build the MUSHRA rating screens from a MUSHRA config.

    :class:`whispy.ExperimentScheduler` randomizes the ``experiment:`` block
    (blocks, sections and conditions) and splits a section with many
    conditions into several screens. This function returns its screens as a
    list, with plain Python values as stimulus ids.

    Parameters
    ----------
    config : str or dict
        Path to the MUSHRA config (e.g. ``configs/drag_and_drop_mushra.yml``)
        or the config that :func:`whispy.utils.read_config` returned. It
        uses the ``experiment:`` block: the blocks and sections; each
        section has ``test`` (the stimulus ids to rate), ``attribute`` and
        optionally ``reference`` and ``section_name``.
    **scheduler_options
        Passed to :class:`whispy.ExperimentScheduler`, e.g.
        ``random_seed=1`` for a reproducible order,
        ``randomize_conditions=False`` to keep the order of the config, or
        ``max_conditions_per_gui=5``.

    Returns
    -------
    list of dict
        One screen per rating window for
        :class:`whispy.ui.DragAndDropMUSHRA`, in presentation order, with
        the keys ``block``, ``section``, ``reference``, ``test`` (a list),
        ``attribute``, ``block_name``, ``section_name``, ``block_changed``,
        ``section_changed`` and ``progress``.

    Raises
    ------
    ValueError
        If the ``experiment:`` block is missing or malformed, or if the
        config has an ``attributes:`` block and a section uses an attribute
        that is not defined there, or an attribute lacks a setting that the
        rating window reads.
    """
    cfg = read_config(config)
    if not isinstance(cfg, dict) or not cfg.get('experiment'):
        raise ValueError(
            "mushra_screens needs an `experiment:` block in the config.")

    # built first: it refuses a malformed `experiment:` block
    scheduler = ExperimentScheduler(
        experiment=cfg['experiment'], **scheduler_options)
    # the rating window reads the scale of its attribute without a default;
    # `attributes:` is not in the config if the caller hands it to the window
    if 'attributes' in cfg:
        _raise_if(attribute_problems(cfg), 'mushra_screens')

    screens = []
    for scheduled in scheduler:
        screen = dict(scheduled)
        screen['test'] = [_plain(stimulus) for stimulus in scheduled['test']]
        screen['reference'] = _plain(scheduled['reference'])
        screens.append(screen)
    return screens


def abx_screens(config: Union[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Build the list of ABX trial screens from an ABX config.

    Every pair under ``pairs:`` is presented ``experiment.repetitions`` times.
    For each trial, X is drawn at random as a copy of A or B, and the trials
    are shuffled if ``experiment.shuffle_trials`` is true. Both use
    ``experiment.seed``, so the same config always gives the same list.

    Parameters
    ----------
    config : str or dict
        Path to the ABX config (e.g. ``configs/abx.yml``) or the config that
        :func:`whispy.utils.read_config` returned. It uses these blocks:

        ``pairs``
            List of ``{a: <id>, b: <id>, name: <text>}``; ``name`` is
            optional (default ``'pair'``) and becomes ``section_name``.
        ``trial``
            ``task`` (the prompt) and optionally ``block_name``
            (default ``'ABX'``).
        ``experiment``
            Optional: ``repetitions`` (default 1), ``shuffle_trials``
            (default true) and ``seed`` (default 0; ``null`` gives a
            different order on every call).

    Returns
    -------
    list of dict
        One screen per trial for :class:`whispy.ui.ABX`, in presentation
        order, with the keys ``a``, ``b``, ``x``, ``task``, ``block``,
        ``section``, ``trial_id`` (1-based), ``block_name``,
        ``section_name`` and ``progress``.

    Raises
    ------
    ValueError
        If ``pairs:`` or ``trial:`` is missing or malformed, if
        ``trial.task`` or a pair's ``a`` or ``b`` is empty, or if
        ``repetitions`` is less than 1.
    """
    cfg = read_config(config)
    trial = _block(cfg, 'trial', 'abx_screens')
    pairs = cfg.get('pairs')
    if not isinstance(pairs, list) or not pairs:
        raise ValueError(
            "abx_screens needs a `pairs:` list with at least one pair in "
            "the config.")
    for number, pair in enumerate(pairs, start=1):
        if not isinstance(pair, dict) or 'a' not in pair or 'b' not in pair:
            raise ValueError(
                f"Pair {number} under `pairs:` must be a mapping with the "
                f"keys `a` and `b`, but it is {pair!r}.")
        for key in ('a', 'b'):
            # an empty value would play nothing: the interval stays silent
            if pair[key] is None:
                raise ValueError(
                    f"Pair {number} under `pairs:` has an empty `{key}:`. "
                    f"Give it a stimulus id.")
    task = _task(trial, 'abx_screens')

    experiment = cfg.get('experiment') or {}
    if not isinstance(experiment, dict):
        raise ValueError(
            "`experiment:` in an ABX config must be a mapping "
            "(repetitions, shuffle_trials, seed).")
    repetitions = int(experiment.get('repetitions', 1))
    if repetitions < 1:
        raise ValueError(
            f"`experiment.repetitions` must be at least 1, but it is "
            f"{repetitions}.")

    rng = random.Random(experiment.get('seed', 0))
    trials = []
    for pair in pairs:
        for _ in range(repetitions):
            # which stimulus X copies
            trials.append((pair, rng.choice([pair['a'], pair['b']])))
    if experiment.get('shuffle_trials', True):
        rng.shuffle(trials)

    return [
        {
            'a': pair['a'], 'b': pair['b'], 'x': x,
            'task': task,
            'block': 0, 'section': 0,
            'trial_id': index,
            'block_name': trial.get('block_name', 'ABX'),
            'section_name': pair.get('name', 'pair'),
            # drives the "Trial X of Y" progress bar (ui.show_progress)
            'progress': {'current': index, 'total': len(trials)},
        }
        for index, (pair, x) in enumerate(trials, start=1)
    ]


def scale_test_screens(
        config: Union[str, Dict[str, Any]],
        **scheduler_options: Any) -> List[Dict[str, Any]]:
    """Build the scale-testing screens, one stimulus each, from a config.

    :class:`whispy.ExperimentScheduler` randomizes the ``experiment:`` block
    (blocks, sections and stimuli, as for MUSHRA). Each of its screens holds
    the stimuli of one section; this function expands them into one screen
    per stimulus and numbers the result.

    Parameters
    ----------
    config : str or dict
        Path to the scale-testing config (e.g. ``configs/scale_testing.yml``)
        or the config that :func:`whispy.utils.read_config` returned. It
        uses these blocks:

        ``experiment``
            The blocks and sections; each section lists its stimulus ids
            under ``test``.
        ``trial``
            ``task`` (the prompt).
        ``per_stimulus_questions``
            Optional mapping from a stimulus id to its own list of
            questions. If it is present, each screen gets a ``questions``
            entry: the list of its stimulus, or the config's ``questions:``
            for a stimulus that the mapping does not name.
    **scheduler_options
        Passed to :class:`whispy.ExperimentScheduler`, e.g.
        ``random_seed=1`` for a reproducible order or
        ``randomize_conditions=False`` to keep the order of the config.

    Returns
    -------
    list of dict
        One screen per stimulus for :class:`whispy.ui.ScaleTest`, in
        presentation order, with the keys ``stimulus``, ``task``, ``block``,
        ``section``, ``block_name``, ``section_name``, ``trial_id``
        (1-based) and ``progress``, plus ``questions`` as described above.

    Raises
    ------
    ValueError
        If ``trial.task`` or ``experiment:`` is missing or empty, if a
        question list (``questions:`` or one in ``per_stimulus_questions``)
        is not a list, holds one question ``id`` twice or has a setting that
        the window would replace by a default (an unknown
        ``interaction_method``, a ``scale_range`` that is not two whole
        numbers from low to high, ...), or if ``per_stimulus_questions``
        names a stimulus that the ``experiment:`` block does not use.
    """
    cfg = read_config(config)
    trial = _block(cfg, 'trial', 'scale_test_screens')
    task = _task(trial, 'scale_test_screens')
    if not cfg.get('experiment'):
        raise ValueError(
            "scale_test_screens needs an `experiment:` block in the config.")

    own_questions = cfg.get('per_stimulus_questions')

    # ScaleTest keeps one answer per question id: refuse a repeated id here,
    # before a window opens, and not when the participant reaches the screen.
    check_unique_question_ids(cfg.get('questions'), 'questions')
    if isinstance(own_questions, dict):
        for stimulus, questions in own_questions.items():
            check_unique_question_ids(
                questions, f'per_stimulus_questions: {stimulus}')

    scheduler = ExperimentScheduler(
        experiment=cfg['experiment'], **scheduler_options)
    # during a session ScaleTest replaces a bad question by a default, so the
    # participant would answer another question than the config asks
    problems = per_stimulus_problems(
        own_questions,
        [_plain(stimulus) for section_screen in scheduler
         for stimulus in section_screen['test']])
    if cfg.get('questions') is not None:
        problems = question_problems(cfg['questions']) + problems
    _raise_if(problems, 'scale_test_screens')

    screens = []
    for section_screen in scheduler:
        for stimulus in section_screen['test']:
            stimulus = _plain(stimulus)
            screen = {
                'stimulus': stimulus,
                'task': task,
                'block': section_screen['block'],
                'section': section_screen['section'],
                'block_name': section_screen['block_name'],
                'section_name': section_screen['section_name'],
            }
            if own_questions is not None:
                screen['questions'] = own_questions.get(
                    stimulus,
                    own_questions.get(str(stimulus), cfg.get('questions')))
            screens.append(screen)

    for index, screen in enumerate(screens, start=1):
        screen['trial_id'] = index
        # drives the "Trial X of Y" progress bar (ui.show_progress)
        screen['progress'] = {'current': index, 'total': len(screens)}
    return screens


def staircase_screen(
        config: Union[str, Dict[str, Any]], level: Any) -> Dict[str, Any]:
    """Build the N-AFC screen of one staircase trial from a staircase config.

    The trial is an odd-one-out: ``test.n_choices - 1`` intervals play
    ``trial.standard`` and one interval plays ``level``, which is the correct
    answer. :class:`whispy.ui.NAFC` shuffles the buttons.

    Parameters
    ----------
    config : str or dict
        Path to the staircase config (e.g. ``configs/staircase_n_afc.yml``)
        or the config that :func:`whispy.utils.read_config` returned. It
        uses ``trial.standard``, ``trial.task``, the optional
        ``trial.block_name`` (default ``'Staircase'``) and
        ``trial.section_name`` (default ``'N-AFC'``), and ``test.n_choices``
        (default 3).
    level
        The stimulus id of the target interval, one of ``trial.levels``.

    Returns
    -------
    dict
        A screen for :class:`whispy.ui.NAFC` with the keys ``test``,
        ``correct``, ``task``, ``block``, ``section``, ``block_name`` and
        ``section_name``. :meth:`whispy.Staircase.next_screen` adds
        ``progress``.

    Raises
    ------
    ValueError
        If ``trial.standard`` or ``trial.task`` is missing or empty, or if
        ``test.n_choices`` is less than 2.
    """
    cfg = read_config(config)
    trial = _block(cfg, 'trial', 'staircase_screen')
    if 'standard' not in trial:
        raise ValueError(
            "staircase_screen needs `trial.standard` in the config.")
    task = _task(trial, 'staircase_screen')
    # an empty standard would play nothing: those intervals stay silent
    if trial['standard'] is None:
        raise ValueError(
            "`trial.standard` in the config is empty. Give it the stimulus "
            "id of the standard.")
    n_choices = int((cfg.get('test') or {}).get('n_choices', 3))
    if n_choices < 2:
        raise ValueError(
            f"`test.n_choices` must be at least 2, but it is {n_choices}.")
    return {
        'test': [trial['standard']] * (n_choices - 1) + [level],
        'correct': level,
        'task': task,
        'block': 0,
        'section': 0,
        'block_name': trial.get('block_name', 'Staircase'),
        'section_name': trial.get('section_name', 'N-AFC'),
    }
