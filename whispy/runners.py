"""Run the screens of a test, one after the other, in one window.

Each test has one function here:

- :func:`run_mushra` shows the MUSHRA rating screens,
- :func:`run_abx` shows the ABX trials,
- :func:`run_scale_test` shows the scale-testing screens,
- :func:`run_staircase` shows the N-AFC trials of an adaptive staircase.

All of them handle the window in the same way:

- With ``parent=host`` (a :class:`whispy.ui.ExperimentHost` that is already
  open) every screen swaps its content into that window. The window stays
  open when the run is complete, so that the next part of the experiment can
  use it.
- Without ``parent`` the function opens its own window and closes it when the
  run is complete. A host that is open at that time stays open below it.
- If anything goes wrong (an error, or an interrupt of the notebook kernel),
  the window is closed before the error is raised again. A window that a
  participant cannot close never stays on the screen, and closing it ends the
  trial that was shown in it (playback, timers, keys).
- If the window is closed during a screen (with ``debug=True`` its close
  button works), or is not open when a screen should be shown (a ``parent``
  that was closed before), the run stops with a :class:`WindowClosedError`.
  A screen that was not submitted never gives a result row.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Iterable, Optional, Tuple, Union

import pandas

from .staircase import Staircase
from .interfaces import StimuliHandler
from .ui import ABX, NAFC, DragAndDropMUSHRA, ExperimentHost, InfoWindow, ScaleTest
from .utils.config import read_config

__all__ = [
    'WindowClosedError', 'run_abx', 'run_mushra', 'run_scale_test',
    'run_staircase']

Config = Union[str, Dict[str, Any]]
Screen = Dict[str, Any]

# shown before the first rating screen of a MUSHRA block, see `run_mushra`
_DEFAULT_BLOCK_MESSAGE = "Please rate the {attribute} next."


class WindowClosedError(RuntimeError):
    """A run stopped because its window was closed before a screen was submitted.

    The window was closed during a screen (with ``debug=True`` its close
    button works), or it was not open when the screen should be shown, for
    example a ``parent`` host that the thank-you cell had closed. Like any
    other error that stops a run, the error carries the results of the
    completed screens in its attribute ``partial_results``; a staircase keeps
    them in ``staircase.get_results()``.
    """


def _require_released(window: Any, what: str) -> None:
    """Stop the run if ``window`` was closed instead of submitted."""
    if window.released:
        return
    raise WindowClosedError(
        f"The window was closed, or was not open, before the participant "
        f"submitted the {what}, so the run stopped. To run again after the "
        f"window was closed, open a new ExperimentHost, or run without "
        f"`parent`.")


class _SafeDict(dict):
    """Format mapping that leaves an unknown ``{placeholder}`` as it is."""

    def __missing__(self, key: str) -> str:
        return '{' + key + '}'


def _ui_block(config: Any) -> Optional[Dict[str, Any]]:
    """Return the ``ui:`` block of a config, or ``None`` if it has none."""
    ui = config.get('ui') if isinstance(config, dict) else None
    return ui if isinstance(ui, dict) else None


def _close_window(window: Any) -> None:
    """Close a window and never raise: this runs while an error is handled."""
    if window is None:
        return
    try:
        window.close()
    except Exception:
        pass


def _open_host(config: Any, debug: bool) -> ExperimentHost:
    """Open the window of a run that was given no ``parent``.

    The window takes its size, monitor and background from the same ``ui:``
    block as the screens that are shown in it. It leaves the host of the
    notebook open: later cells still show their screens there, and the run
    always closes its own window.
    """
    return ExperimentHost(
        design=_ui_block(config), debug=debug, replace_open=False)


def _append(
        results: Optional[pandas.DataFrame],
        rows: pandas.DataFrame) -> pandas.DataFrame:
    """Add the rows of one screen to the results of the run."""
    if not isinstance(rows, pandas.DataFrame):
        raise TypeError(
            "`run_trial` must return the results of its screen as a pandas "
            f"DataFrame, but it returned {type(rows).__name__}.")
    if results is None:
        return rows.reset_index(drop=True)
    return pandas.concat([results, rows], ignore_index=True)


def _attach_partial_results(
        error: BaseException, results: Optional[pandas.DataFrame]) -> None:
    """Keep the results of the completed screens on the error (failsafe)."""
    if results is None or not len(results):
        return
    try:
        error.partial_results = results  # type: ignore[attr-defined]
        error.add_note(
            "The results of the screens that were completed before this "
            "error are in the attribute `partial_results` of the error "
            "(in a notebook: `import sys; sys.last_value.partial_results`).")
    except Exception:
        pass


def _run_screens(
        screens: Iterable[Screen],
        run_trial: Callable[[Screen, Any], pandas.DataFrame],
        *,
        config: Any,
        parent: Any,
        after_trial: Optional[Callable[[pandas.DataFrame], Any]],
        debug: bool) -> pandas.DataFrame:
    """Show every screen in one window and collect the results.

    This is the one place that owns the window of a run: see the module
    docstring for the rules.
    """
    screens = list(screens)
    own_host = parent is None
    host = parent
    results: Optional[pandas.DataFrame] = None
    try:
        if own_host:
            host = _open_host(config, debug)
        for screen in screens:
            results = _append(results, run_trial(screen, host))
            if after_trial is not None:
                after_trial(results)
    except BaseException as error:
        # do not leave a fullscreen window that nobody can close
        _close_window(host)
        _attach_partial_results(error, results)
        raise
    if own_host:
        _close_window(host)
    return results if results is not None else pandas.DataFrame()


def run_abx(
        screens: Iterable[Screen],
        stimuli_handler: StimuliHandler,
        config: Config,
        *,
        parent: Any = None,
        after_trial: Optional[Callable[[pandas.DataFrame], Any]] = None,
        run_trial: Optional[Callable[[Screen, Any], pandas.DataFrame]] = None,
        debug: bool = False) -> pandas.DataFrame:
    """Run ABX trials in one window and return their results.

    Parameters
    ----------
    screens : iterable of dict
        The trials, as built by :func:`whispy.abx_screens`.
    stimuli_handler : StimuliHandler
        Plays the stimuli, as built by
        :func:`whispy.interfaces.build_stimuli_handler`.
    config : str or dict
        Path to the ABX config (e.g. ``configs/abx.yml``) or the config that
        :func:`whispy.utils.read_config` returned.
    parent : window, optional
        An open :class:`whispy.ui.ExperimentHost` to show the trials in. It
        stays open after the last trial. The default ``None`` opens a window
        for this run and closes it after the last trial.
    after_trial : callable, optional
        Called after every trial as ``after_trial(results)`` with the
        results so far, e.g. the ``save`` of a
        :class:`whispy.utils.ResultsAutosaver`.
    run_trial : callable, optional
        ``run_trial(screen, parent) -> pandas.DataFrame`` shows one trial in
        the window ``parent`` and returns its result rows. The default shows
        a :class:`whispy.ui.ABX` window.
    debug : bool, optional
        Passed to the windows: ``True`` enables the close button and relaxes
        the checks before submit. The default is ``False``.

    Returns
    -------
    pandas.DataFrame
        One row per trial, see :meth:`whispy.ui.ABX.get_results`. Empty if
        ``screens`` is empty.

    Notes
    -----
    If a trial or ``after_trial`` raises, the window is closed (also a
    ``parent``), and the error is raised again. The results of the completed
    trials are then in the attribute ``partial_results`` of the error. A
    window that is closed during a trial, or is not open, raises
    :class:`WindowClosedError` in the same way.
    """
    config = read_config(config)

    def show_abx(screen: Screen, host: Any) -> pandas.DataFrame:
        window = ABX(
            screen=screen, stimuli_handler=stimuli_handler,
            abx_config=config, blocking=True, debug=debug, parent=host)
        _require_released(window, "ABX trial")
        return window.get_results()

    return _run_screens(
        screens, run_trial or show_abx, config=config, parent=parent,
        after_trial=after_trial, debug=debug)


def run_scale_test(
        screens: Iterable[Screen],
        stimuli_handler: StimuliHandler,
        config: Config,
        *,
        parent: Any = None,
        after_trial: Optional[Callable[[pandas.DataFrame], Any]] = None,
        run_trial: Optional[Callable[[Screen, Any], pandas.DataFrame]] = None,
        debug: bool = False) -> pandas.DataFrame:
    """Run scale-testing screens in one window and return their results.

    Parameters
    ----------
    screens : iterable of dict
        The screens, as built by :func:`whispy.scale_test_screens`.
    stimuli_handler : StimuliHandler
        Plays the stimuli, as built by
        :func:`whispy.interfaces.build_stimuli_handler`.
    config : str or dict
        Path to the scale-testing config (e.g. ``configs/scale_testing.yml``)
        or the config that :func:`whispy.utils.read_config` returned.
    parent : window, optional
        An open :class:`whispy.ui.ExperimentHost` to show the screens in. It
        stays open after the last screen. The default ``None`` opens a window
        for this run and closes it after the last screen.
    after_trial : callable, optional
        Called after every screen as ``after_trial(results)`` with the
        results so far, e.g. the ``save`` of a
        :class:`whispy.utils.ResultsAutosaver`.
    run_trial : callable, optional
        ``run_trial(screen, parent) -> pandas.DataFrame`` shows one screen in
        the window ``parent`` and returns its result rows. The default shows
        a :class:`whispy.ui.ScaleTest` window.
    debug : bool, optional
        Passed to the windows: ``True`` enables the close button and relaxes
        the checks before submit. The default is ``False``.

    Returns
    -------
    pandas.DataFrame
        One row per question and stimulus, see
        :meth:`whispy.ui.ScaleTest.get_results`. Empty if ``screens`` is
        empty.

    Notes
    -----
    If a screen or ``after_trial`` raises, the window is closed (also a
    ``parent``), and the error is raised again. The results of the completed
    screens are then in the attribute ``partial_results`` of the error. A
    window that is closed during a screen, or is not open, raises
    :class:`WindowClosedError` in the same way.
    """
    config = read_config(config)

    def show_scale_test(screen: Screen, host: Any) -> pandas.DataFrame:
        window = ScaleTest(
            screen=screen, stimuli_handler=stimuli_handler,
            scale_test_config=config, blocking=True, debug=debug, parent=host)
        _require_released(window, "scale-testing screen")
        return window.get_results()

    return _run_screens(
        screens, run_trial or show_scale_test, config=config, parent=parent,
        after_trial=after_trial, debug=debug)


def _block_message(config: Any, screen: Screen) -> Optional[str]:
    """Return the text that announces the block of ``screen``, or ``None``."""
    ui = _ui_block(config) or {}
    template = ui.get('block_message', _DEFAULT_BLOCK_MESSAGE)
    if template is None or not str(template).strip():
        return None
    try:
        return str(template).format_map(_SafeDict(screen))
    except Exception:
        # a broken template must not stop a running experiment
        return _DEFAULT_BLOCK_MESSAGE.format_map(_SafeDict(screen))


def run_mushra(
        screens: Iterable[Screen],
        stimuli_handler: StimuliHandler,
        config: Config,
        *,
        parent: Any = None,
        after_trial: Optional[Callable[[pandas.DataFrame], Any]] = None,
        run_trial: Optional[Callable[[Screen, Any], pandas.DataFrame]] = None,
        debug: bool = False) -> pandas.DataFrame:
    """Run MUSHRA rating screens in one window and return their results.

    Before the first screen of each block (a screen with
    ``block_changed: True``), a short info screen announces the block. Its
    text is ``ui.block_message`` in the config; set that key to ``null`` to
    show no info screen.

    Parameters
    ----------
    screens : iterable of dict
        The rating screens, as built by :func:`whispy.mushra_screens`.
    stimuli_handler : StimuliHandler
        Plays the stimuli, as built by
        :func:`whispy.interfaces.build_stimuli_handler`.
    config : str or dict
        Path to the MUSHRA config (e.g. ``configs/drag_and_drop_mushra.yml``)
        or the config that :func:`whispy.utils.read_config` returned.
    parent : window, optional
        An open :class:`whispy.ui.ExperimentHost` to show the screens in. It
        stays open after the last screen. The default ``None`` opens a window
        for this run and closes it after the last screen.
    after_trial : callable, optional
        Called after every rating screen as ``after_trial(results)`` with
        the results so far, e.g. the ``save`` of a
        :class:`whispy.utils.ResultsAutosaver`.
    run_trial : callable, optional
        ``run_trial(screen, parent) -> pandas.DataFrame`` shows one screen in
        the window ``parent`` and returns its result rows. The default shows
        the info screen of a new block and then a
        :class:`whispy.ui.DragAndDropMUSHRA` window.
    debug : bool, optional
        Passed to the windows: ``True`` enables the close button and relaxes
        the checks before Continue. The default is ``False``.

    Returns
    -------
    pandas.DataFrame
        One row per rated stimulus, see
        :meth:`whispy.ui.DragAndDropMUSHRA.get_results`. Empty if ``screens``
        is empty.

    Notes
    -----
    If a screen or ``after_trial`` raises, the window is closed (also a
    ``parent``), and the error is raised again. The results of the completed
    screens are then in the attribute ``partial_results`` of the error. A
    window that is closed during a screen, or is not open, raises
    :class:`WindowClosedError` in the same way.
    """
    config = read_config(config)

    def show_mushra(screen: Screen, host: Any) -> pandas.DataFrame:
        if screen.get('block_changed'):
            message = _block_message(config, screen)
            if message is not None:
                info = InfoWindow(
                    message, blocking=True, debug=debug, parent=host)
                _require_released(info, "info screen of the block")
        window = DragAndDropMUSHRA(
            screen=screen, stimuli_handler=stimuli_handler,
            drag_and_drop_mushra=config, blocking=True, debug=debug,
            parent=host)
        _require_released(window, "MUSHRA screen")
        return window.get_results()

    return _run_screens(
        screens, run_trial or show_mushra, config=config, parent=parent,
        after_trial=after_trial, debug=debug)


def run_staircase(
        staircase: Staircase,
        stimuli_handler: StimuliHandler,
        config: Config,
        *,
        parent: Any = None,
        after_trial: Optional[Callable[[pandas.DataFrame], Any]] = None,
        run_trial: Optional[Callable[
            [Screen, Any], Union[bool, Tuple[bool, Optional[float]]]]] = None,
        debug: bool = False) -> pandas.DataFrame:
    """Run an adaptive staircase of N-AFC trials in one window.

    The staircase decides the level of each trial from the answers so far,
    so there is no list of screens: this function shows the trials until
    ``staircase`` has finished.

    Parameters
    ----------
    staircase : Staircase
        The staircase to run, as built by
        :meth:`whispy.Staircase.from_config`. It holds the results and the
        threshold after the run. Build a new one for every run: a staircase
        that already has trials raises a ``RuntimeError`` before any trial
        is shown, and its trials stay in ``staircase.get_results()``.
    stimuli_handler : StimuliHandler
        Plays the stimuli, as built by
        :func:`whispy.interfaces.build_stimuli_handler`.
    config : str or dict
        Path to the staircase config (e.g. ``configs/staircase_n_afc.yml``)
        or the config that :func:`whispy.utils.read_config` returned.
    parent : window, optional
        An open :class:`whispy.ui.ExperimentHost` to show the trials in. It
        stays open after the last trial. The default ``None`` opens a window
        for this run and closes it after the last trial.
    after_trial : callable, optional
        Called after every trial as ``after_trial(results)`` with the trial
        history so far, e.g. the ``save`` of a
        :class:`whispy.utils.ResultsAutosaver`.
    run_trial : callable, optional
        ``run_trial(screen, parent) -> bool`` shows one trial in the window
        ``parent`` and returns whether the answer was correct. The default
        shows a :class:`whispy.ui.NAFC` window. It can also return
        ``(correct, rt)`` with the response time in seconds; without an
        ``rt`` the staircase measures the time that ``run_trial`` takes.
    debug : bool, optional
        Passed to the windows: ``True`` enables the close button and relaxes
        the checks before submit. The default is ``False``.

    Returns
    -------
    pandas.DataFrame
        One row per trial, see :meth:`whispy.Staircase.get_results`. ``rt``
        is the one of the N-AFC window, see
        :meth:`whispy.ui.NAFC.get_results`.

    Notes
    -----
    If a trial or ``after_trial`` raises, the window is closed (also a
    ``parent``), and the error is raised again. The completed trials are
    then still in ``staircase.get_results()``. A window that is closed during
    a trial, or is not open, raises :class:`WindowClosedError` in the same
    way, and the trial that was not answered gives no row.
    """
    config = read_config(config)

    def show_nafc(screen: Screen, host: Any) -> Tuple[bool, Optional[float]]:
        window = NAFC(
            screen=screen, stimuli_handler=stimuli_handler,
            n_afc_config=config, blocking=True, debug=debug, parent=host)
        _require_released(window, "N-AFC trial")
        row = window.get_results().iloc[0]
        return bool(row['correct_bool']), row['rt']

    trial = run_trial or show_nafc
    own_host = parent is None
    host = parent
    try:
        staircase._require_unused()    # before a window opens
        if own_host:
            host = _open_host(config, debug)
        results = staircase.run(
            lambda screen: trial(screen, host), after_trial=after_trial)
    except BaseException:
        # do not leave a fullscreen window that nobody can close
        _close_window(host)
        raise
    if own_host:
        _close_window(host)
    return results
