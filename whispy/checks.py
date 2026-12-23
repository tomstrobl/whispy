"""Check every config of an experiment before its first window opens.

:func:`check_experiment` is the one call in the setup cell of a notebook. It
runs the checks of all files that the session will read and raises one error
that lists every mistake, so a session never stops, or silently does
something else, after the participant has sat down.

The rules live in ``whispy/utils/config_checks.py`` (keys and values) and
``whispy/utils/stimuli_checks.py`` (the stimulus set).
"""
from __future__ import annotations

import os
from typing import Any, Callable, Dict, Iterable, List, Tuple

from .screens import abx_screens, mushra_screens, scale_test_screens
from .staircase import Staircase
from .utils.config_checks import (
    DESIGN_FILE, TESTS, design_problems, experiment_config_problems,
    info_screen_problems, load_config, participant_id_problems,
    questionnaire_problems, raise_problems)
from .utils.stimuli_checks import check_stimuli

__all__ = ['check_experiment']

# what the notebook builds from the config of each test before the run
_BUILDERS: Dict[str, Callable[[Any], Any]] = {
    'abx': abx_screens,
    'mushra': mushra_screens,
    'scale_test': scale_test_screens,
    'staircase': Staircase.from_config,
}


def _as_list(sources: Any) -> List[Any]:
    """The configs as a list; one config alone counts as a list of one."""
    if sources is None:
        return []
    if isinstance(sources, (str, os.PathLike, dict)):
        return [sources]
    return list(sources)


def check_experiment(
        test: str,
        config: Any,
        stimuli_dir: Any = None,
        *,
        info_screens: Iterable[Any] = (),
        participant_id: Any = None,
        questionnaires: Iterable[Any] = ()) -> None:
    """Check everything an experiment reads, before its first window opens.

    Call it in the setup cell of a notebook with every config the session
    uses. It opens no window, plays nothing and needs no display; with
    ``output: sounddevice`` it needs the output device that will play the
    stimuli. It prints the report of :func:`whispy.utils.check_stimuli` and
    then checks:

    - the config of the test and ``configs/design.yml``: every key is one
      that whispy reads (a misspelled key would be ignored), every value is
      one that the windows can use, and nothing that a window needs is
      missing,
    - the stimulus set (:func:`whispy.utils.check_stimuli`),
    - that the screens of the test can be built,
    - the info screens, the participant id window and the questionnaires.

    Parameters
    ----------
    test : str
        The listening test: ``'abx'``, ``'mushra'``, ``'scale_test'`` or
        ``'staircase'``, as in ``whispy.run_abx`` and so on.
    config : str, os.PathLike or dict
        The config of the test, e.g. ``configs/abx.yml``.
    stimuli_dir : str or os.PathLike, optional
        Folder holding the WAVs. Required for ``output: sounddevice``.
    info_screens : iterable of str, os.PathLike or dict, optional
        The configs of the info screens, e.g. ``configs/welcome.yml`` and
        ``configs/thanks.yml``.
    participant_id : str, os.PathLike or dict, optional
        The config of the participant id window.
    questionnaires : iterable of str, os.PathLike or dict, optional
        The configs of the questionnaires.

    Raises
    ------
    ValueError
        If a problem was found, or if ``test`` is unknown. One error lists
        every problem of every file: the file, the key, the wrong value and
        what is allowed.

    Examples
    --------
    .. code-block:: python

        import whispy

        whispy.check_experiment(
            'abx', '../configs/abx.yml', 'demo_stimuli/abx',
            info_screens=['../configs/welcome.yml', '../configs/thanks.yml'],
            participant_id='../configs/participant_id.yml',
            questionnaires=[
                '../configs/questionnaires/questionnaire_consent.yml'])
    """
    if test not in TESTS:
        raise ValueError(
            f"check_experiment does not know the test {test!r}. Use one of "
            + ", ".join(repr(name) for name in TESTS) + ".")

    found: List[Tuple[Any, List[str]]] = [(DESIGN_FILE, design_problems())]

    problems = experiment_config_problems(test, config)
    cfg, unreadable = load_config(config)
    if isinstance(cfg, dict) and not unreadable:
        try:
            check_stimuli(cfg, stimuli_dir, strict=True)
        except ValueError as error:
            problems.append(str(error))
        if not problems:
            # the rules that only the builders know
            try:
                _BUILDERS[test](cfg)
            except ValueError as error:
                problems.append(str(error))
    found.append((config, problems))

    found += [(source, info_screen_problems(source)) for source in _as_list(info_screens)]
    if participant_id is not None:
        found.append((participant_id, participant_id_problems(participant_id)))
    found += [(source, questionnaire_problems(source))
              for source in _as_list(questionnaires)]

    raise_problems(found)
    names = [source for source, _ in found if not isinstance(source, (dict, list))]
    print("All good: every setting is fine in\n"
          + "\n".join(f"  {name}" for name in names))
