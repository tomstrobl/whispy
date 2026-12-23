from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union
import numbers
import random
import time

import numpy
import pandas

from .screens import staircase_screen
from .utils.config import read_config
from .utils.config_checks import STAIRCASE_KEYS


# Mapping from internal step direction to a human-readable label used in the
# results table. -1 lowers the level (harder), +1 raises it (easier).
_STEP_LABEL = {-1: "down", 0: "", 1: "up"}


class Staircase:
    """Adaptive transformed up/down staircase for N-AFC tasks.

    The staircase tracks an index into an ordered list of stimulus ``levels``
    (assumed to run from least to most discriminable, e.g. soundfiles of
    increasing intensity). After each trial the level is adjusted with a
    transformed up/down rule (Levitt, 1971):

    - step **down** (toward a *lower*, harder level) after ``n_down``
      consecutive correct responses,
    - step **up** (toward a *higher*, easier level) after ``n_up`` consecutive
      incorrect responses.

    The default ``n_up=1`` / ``n_down=2`` ("1-up/2-down") converges on the
    stimulus level yielding ~70.7% correct. The run ends as soon as either
    ``max_reversals`` reversals or ``max_trials`` trials have occurred,
    whichever comes first.

    The class is intentionally free of any GUI/audio dependency so it can be
    unit tested without a display. Drive it with :meth:`run` or the explicit
    :attr:`finished` / :meth:`next_screen` / :meth:`update` loop and present
    each trial with :class:`whispy.ui.NAFC`.

    One staircase holds the answers of one run: build a new one for every
    run. :meth:`run` refuses a staircase that already has trials.

    Parameters
    ----------
    levels : sequence
        Ordered stimulus levels from least to most discriminable. Each element
        is passed unchanged to ``build_screen``. If the elements are numeric,
        :meth:`threshold` reports the threshold in their units; otherwise it
        reports the mean reversal *index*.
    build_screen : callable, optional
        Callback mapping the current level value to an :class:`NAFC` ``screen``
        dict, i.e. ``build_screen(level) -> dict``. Required for
        :meth:`next_screen` and :meth:`run`; if ``None`` you must build the
        screen yourself from :attr:`current_level`.
    n_up : int, optional
        Number of consecutive incorrect responses that trigger a step up
        (easier). The default is ``1``.
    n_down : int, optional
        Number of consecutive correct responses that trigger a step down
        (harder). The default is ``2``.
    step : int, optional
        Number of levels moved per step. The default is ``1``.
    big_step : int, optional
        Optional larger step size used during the first
        ``reversals_for_big_step`` reversals. The default is ``None``.
    reversals_for_big_step : int, optional
        Number of reversals for which ``big_step`` is used before falling back
        to ``step``. The default is ``0``.
    start_index : int, optional
        Index into ``levels`` of the first trial. The default is ``0``.
    max_reversals : int, optional
        Stop after this many reversals. The default is ``8``.
    max_trials : int, optional
        Stop after this many trials. The default is ``60``.
    reversals_for_threshold : int, optional
        Number of final reversals averaged by :meth:`threshold`. The default is
        ``6``.

    Examples
    --------
    .. code-block:: python

        import whispy

        files = [1, 2, 3, 4]  # stimulus ids of increasing intensity

        def build_screen(level):
            # one target interval among two standards (stimulus id 1)
            return {"test": [1, 1, level], "correct": level,
                    "attribute": "difference"}

        staircase = whispy.Staircase(files, build_screen=build_screen,
                                     n_up=1, n_down=2)

        # the handler that plays the stimuli (it follows the `output:` key)
        config = "configs/staircase_n_afc.yml"
        handler = whispy.interfaces.build_stimuli_handler(
            config, "examples/demo_stimuli/staircase")

        def run_trial(screen):
            naf = whispy.ui.NAFC(screen=screen, stimuli_handler=handler,
                                 n_afc_config=config)
            return bool(naf.get_results()["correct_bool"].iloc[0])

        results = staircase.run(run_trial)
        print(staircase.threshold())
    """

    def __init__(
        self,
        levels: Sequence[Any],
        *,
        build_screen: Optional[Callable[[Any], Dict[str, Any]]] = None,
        n_up: int = 1,
        n_down: int = 2,
        step: int = 1,
        big_step: Optional[int] = None,
        reversals_for_big_step: int = 0,
        start_index: int = 0,
        max_reversals: int = 8,
        max_trials: int = 60,
        reversals_for_threshold: int = 6,
    ) -> None:
        self._levels = list(levels)
        if not self._levels:
            raise ValueError("levels must contain at least one element")

        if not 0 <= int(start_index) < len(self._levels):
            raise ValueError("start_index must be a valid index into levels")

        if int(n_up) < 1 or int(n_down) < 1:
            raise ValueError("n_up and n_down must be >= 1")
        if int(step) < 1:
            raise ValueError("step must be >= 1")
        if big_step is not None and int(big_step) < 1:
            raise ValueError("big_step must be >= 1")
        if int(reversals_for_big_step) < 0:
            raise ValueError("reversals_for_big_step must be >= 0")
        if int(max_reversals) < 1 or int(max_trials) < 1:
            raise ValueError("max_reversals and max_trials must be >= 1")
        if int(reversals_for_threshold) < 1:
            raise ValueError("reversals_for_threshold must be >= 1")

        self._build_screen = build_screen
        self._n_up = int(n_up)
        self._n_down = int(n_down)
        self._step = int(step)
        self._big_step = None if big_step is None else int(big_step)
        self._reversals_for_big_step = int(reversals_for_big_step)
        self._max_reversals = int(max_reversals)
        self._max_trials = int(max_trials)
        self._reversals_for_threshold = int(reversals_for_threshold)

        # mutable run state
        self._index = int(start_index)
        self._consec_correct = 0
        self._consec_incorrect = 0
        self._last_step_dir = 0  # -1 down, +1 up, 0 none yet
        self._trial = 0
        self._finished = False
        self._history: List[Dict[str, Any]] = []
        self._reversals: List[Dict[str, Any]] = []
        # response timer: started here and after each update(), restarted by
        # next_screen(), so a loop without build_screen still records rt
        self._start_time = time.time()

    @classmethod
    def from_config(
        cls,
        config: Union[str, Dict[str, Any]],
        *,
        build_screen: Optional[Callable[[Any], Dict[str, Any]]] = None,
        **overrides: Any,
    ) -> "Staircase":
        """Create a staircase from a staircase config.

        The levels come from ``trial.levels`` and the adaptive rule from the
        ``staircase:`` block, whose keys are the keyword arguments of this
        class. A negative ``staircase.start_index`` counts from the end, so
        ``-1`` starts at the last (easiest) level.

        Parameters
        ----------
        config : str or dict
            Path to the staircase config (e.g.
            ``configs/staircase_n_afc.yml``) or the config that
            :func:`whispy.utils.read_config` returned.
        build_screen : callable, optional
            ``build_screen(level) -> dict``. The default is the odd-one-out
            trial of :func:`whispy.staircase_screen`, built from the same
            config.
        **overrides
            Keyword arguments of this class that replace the values of the
            ``staircase:`` block, e.g. ``max_trials=20``.

        Returns
        -------
        Staircase
            A new staircase at its start level.

        Raises
        ------
        ValueError
            If ``trial.levels`` is missing or empty or has an empty item, if
            the default
            ``build_screen`` is used and a level equals ``trial.standard``,
            if the ``staircase:``
            block has a key that is not a parameter of this class, or if a
            value is not valid (see the class parameters).
        """
        cfg = read_config(config)
        trial = cfg.get("trial") if isinstance(cfg, dict) else None
        levels = trial.get("levels") if isinstance(trial, dict) else None
        if not isinstance(levels, (list, tuple)) or not levels:
            raise ValueError(
                "Staircase.from_config needs a non-empty `trial.levels` "
                "list in the config.")
        # an empty level plays nothing: the target interval stays silent
        for number, level in enumerate(levels, start=1):
            if level is None:
                raise ValueError(
                    f"`trial.levels` has an empty item {number}. Give it a "
                    f"stimulus id, or remove it.")

        rule = cfg.get("staircase") or {}
        if not isinstance(rule, dict):
            raise ValueError("`staircase:` in the config must be a mapping.")
        allowed = set(STAIRCASE_KEYS)
        unknown = sorted(set(rule) - allowed)
        if unknown:
            raise ValueError(
                f"Unknown key(s) under `staircase:` in the config: "
                f"{', '.join(map(str, unknown))}. "
                f"Allowed keys: {', '.join(sorted(allowed))}.")
        kwargs = {**rule, **overrides}

        # allow -1 = easiest (last) level
        start_index = kwargs.get("start_index", 0)
        if int(start_index) < 0:
            kwargs["start_index"] = int(start_index) + len(levels)

        if build_screen is None:
            staircase_screen(cfg, levels[0])  # fail now on a bad trial block
            # a level equal to the standard plays the same stimulus in every
            # interval, so every button would count as correct; ids are
            # compared as text because the handlers play 1 and "1" alike
            standard = trial["standard"]
            same = [level for level in levels if str(level) == str(standard)]
            if same:
                raise ValueError(
                    f"`trial.levels` contains {same[0]!r}, which is also "
                    f"`trial.standard` ({standard!r}). At that level every "
                    f"interval plays the same stimulus and every answer "
                    f"counts as correct. Remove it from `trial.levels`.")

            def build_screen(level):
                return staircase_screen(cfg, level)

        return cls(levels, build_screen=build_screen, **kwargs)

    # --------------------------------------------------------------- state
    @property
    def finished(self) -> bool:
        """Whether the stopping criterion has been reached."""
        return self._finished

    @property
    def current_index(self) -> int:
        """Index into ``levels`` of the level to present next."""
        return self._index

    @property
    def current_level(self) -> Any:
        """Level value to present next (``levels[current_index]``)."""
        return self._levels[self._index]

    @property
    def n_reversals(self) -> int:
        """Number of reversals recorded so far."""
        return len(self._reversals)

    def next_screen(self) -> Dict[str, Any]:
        """Build the ``screen`` dict for the current level.

        A ``progress`` entry (``{"current": trial number, "total":
        max_trials}``) is added so the UI can show a trial-progress bar.
        ``total`` is the upper bound: a run that converges via
        ``max_reversals`` stops earlier. A ``progress`` already set by
        ``build_screen`` is kept untouched.

        Returns
        -------
        dict
            The result of ``build_screen(current_level)``.

        Raises
        ------
        ValueError
            If no ``build_screen`` callback was provided.
        RuntimeError
            If the staircase has already finished.
        """
        self._start_time = time.time()
        if self._build_screen is None:
            raise ValueError(
                "No build_screen callback was provided; build the screen "
                "yourself from `current_level`.")
        if self._finished:
            raise RuntimeError("staircase has finished; no further trials")
        screen = self._build_screen(self.current_level)
        if isinstance(screen, dict):
            screen.setdefault(
                "progress",
                {"current": self._trial + 1, "total": self._max_trials})
        return screen

    # --------------------------------------------------------------- driving
    def update(self, correct: bool, rt: Optional[float] = None) -> None:
        """Record the response for the current trial and advance the level.

        Parameters
        ----------
        correct : bool
            Whether the participant's response on the current trial was
            correct.
        rt : float, optional
            The response time in seconds, e.g. the ``rt`` that the
            :class:`whispy.ui.NAFC` window measured. By default the staircase
            measures it: from the last :meth:`next_screen`, or, without one,
            from the previous :meth:`update` (the construction for the first
            trial), so a loop without ``build_screen`` works too.

        Raises
        ------
        RuntimeError
            If the staircase has already finished.
        """
        if self._finished:
            raise RuntimeError("staircase has finished; cannot update further")
        self._rt = time.time() - self._start_time
        if rt is not None:
            self._rt = float(rt)

        correct = bool(correct)
        self._trial += 1
        presented_index = self._index

        # transformed up/down counters
        if correct:
            self._consec_correct += 1
            self._consec_incorrect = 0
        else:
            self._consec_incorrect += 1
            self._consec_correct = 0

        # decide whether (and which way) to step
        step_dir = 0
        if self._consec_correct >= self._n_down:
            step_dir = -1  # down = lower intensity = harder
            self._consec_correct = 0
        elif self._consec_incorrect >= self._n_up:
            step_dir = +1  # up = higher intensity = easier
            self._consec_incorrect = 0

        # a reversal is a change of direction relative to the last actual step
        is_reversal = (
            step_dir != 0
            and self._last_step_dir != 0
            and step_dir != self._last_step_dir
        )
        if is_reversal:
            self._reversals.append({
                "trial": self._trial,
                "index": presented_index,
                "level": self._levels[presented_index],
            })

        self._history.append({
            "trial": self._trial,
            "level_index": presented_index,
            "level": self._levels[presented_index],
            "correct": correct,
            "step": _STEP_LABEL[step_dir],
            "reversal": is_reversal,
            "rt": self._rt,
        })

        # apply the step, clamped to the available level range
        if step_dir != 0:
            if (
                self._big_step is not None
                and self._reversals_for_big_step > 0
                and len(self._reversals) < self._reversals_for_big_step
            ):
                step_size = self._big_step
            else:
                step_size = self._step

            self._index = max(
                0, min(len(self._levels) - 1, self._index + step_dir * step_size))
            self._last_step_dir = step_dir

        # stop on whichever criterion is reached first
        if (len(self._reversals) >= self._max_reversals
                or self._trial >= self._max_trials):
            self._finished = True

        # the next trial's response time counts from here unless
        # next_screen() restarts it when the screen is shown
        self._start_time = time.time()

    def _require_unused(self) -> None:
        """Refuse to start a run on a staircase that already has trials."""
        if not self._history:
            return
        raise RuntimeError(
            f"This staircase already has {len(self._history)} trial(s) from "
            f"an earlier run, so no new run was started: the answers of two "
            f"runs would be mixed. To run the test again, build a new "
            f"staircase: run the notebook cell with "
            f"`whispy.Staircase.from_config(...)` again and then this cell, "
            f"or, in a full experiment, restart the kernel and click "
            f"Run All. The answers so far are still in "
            f"`staircase.get_results()`; if they are not saved yet, save "
            f"them first, because both ways discard them.")

    def run(
        self,
        run_trial: Callable[
            [Dict[str, Any]], Union[bool, Tuple[bool, Optional[float]]]],
        after_trial: Optional[Callable[[pandas.DataFrame], Any]] = None,
    ) -> pandas.DataFrame:
        """Run the staircase to completion using a trial callback.

        A run needs a new staircase, so that the answers of two runs never
        mix.

        Parameters
        ----------
        run_trial : callable
            Function called once per trial as ``run_trial(screen) -> bool``,
            where ``screen`` is produced by ``build_screen`` and the return
            value is whether the response was correct. It can also return
            ``(correct, rt)`` with the response time in seconds; without an
            ``rt`` the staircase measures it, see :meth:`update`.
        after_trial : callable, optional
            Called after every completed trial as ``after_trial(results)``
            with the trial history so far (as returned by
            :meth:`get_results`) — e.g. pass a
            ``whispy.utils.ResultsAutosaver``'s ``save`` for crash-safe
            incremental saving.

        Returns
        -------
        pandas.DataFrame
            The trial history, as returned by :meth:`get_results`.

        Raises
        ------
        RuntimeError
            If the staircase already has trials, from a run that was stopped
            or finished or from :meth:`update`. No trial is shown, and the
            earlier trials stay in :meth:`get_results`.
        """
        self._require_unused()
        while not self._finished:
            screen = self.next_screen()
            answer = run_trial(screen)
            correct, rt = answer if isinstance(answer, tuple) else (answer, None)
            self.update(correct, rt=rt)
            if after_trial is not None:
                after_trial(self.get_results())
        return self.get_results()

    # --------------------------------------------------------------- results
    def reversal_levels(self) -> List[Any]:
        """Return the stimulus level at each reversal, in order."""
        return [r["level"] for r in self._reversals]

    def threshold(self) -> Optional[float]:
        """Estimate the threshold from the final reversals.

        Returns
        -------
        float or None
            The mean stimulus level over the last ``reversals_for_threshold``
            reversals when the levels are real numbers (Python or NumPy, not
            booleans), otherwise the mean reversal *index*. Always a plain
            ``float``. ``None`` if no reversals have occurred yet.
        """
        if not self._reversals:
            return None

        used = self._reversals[-self._reversals_for_threshold:]
        levels = [r["level"] for r in used]
        # numbers.Real also takes NumPy numbers (np.arange levels, float32);
        # booleans are no stimulus levels, so they count as names.
        numeric = all(
            isinstance(v, numbers.Real) and not isinstance(v, (bool, numpy.bool_))
            for v in levels)
        if numeric:
            return float(sum(float(v) for v in levels) / len(levels))
        indices = [r["index"] for r in used]
        return float(sum(indices) / len(indices))

    def get_results(self) -> pandas.DataFrame:
        """Return the per-trial history as a data frame.

        Returns
        -------
        pandas.DataFrame
            One row per trial with columns ``trial``, ``level_index``,
            ``level``, ``correct``, ``step`` (``"up"``/``"down"``/``""``),
            ``reversal``, and ``rt`` (response time in seconds, see
            :meth:`update`).
        """
        columns = ["trial", "level_index", "level", "correct", "step", "reversal", "rt"]
        return pandas.DataFrame(self._history, columns=columns)


def simulate_staircase(
        config: Union[str, Dict[str, Any]],
        *,
        p_correct: Optional[Dict[Any, float]] = None,
        seed: Optional[int] = 0,
        **overrides: Any) -> Staircase:
    """Run a staircase config with a simulated listener, without a window.

    Use it as a dry run: it shows how many trials and reversals a config
    gives and where the threshold lands, before a participant is seated.

    Parameters
    ----------
    config : str or dict
        Path to the staircase config (e.g. ``configs/staircase_n_afc.yml``)
        or the config that :func:`whispy.utils.read_config` returned.
    p_correct : dict, optional
        The simulated listener: the probability of a correct answer for each
        level in ``trial.levels``. By default the probability rises in equal
        steps from just above chance (``1 / test.n_choices + 0.05``) at the
        first, hardest level to ``0.98`` at the last, easiest level.
    seed : int, optional
        Seed of the random answers. The default ``0`` gives the same run on
        every call; ``None`` gives a different run each time.
    **overrides
        Passed to :meth:`Staircase.from_config`, e.g. ``max_trials=20``.

    Returns
    -------
    Staircase
        The finished staircase: use its ``get_results()``, ``threshold()``,
        ``n_reversals`` and ``reversal_levels()``.

    Raises
    ------
    ValueError
        If the config is not valid (see :meth:`Staircase.from_config`), or if
        ``p_correct`` has no entry for a level or an entry outside 0..1.
    """
    cfg = read_config(config)
    staircase = Staircase.from_config(cfg, **overrides)
    levels = list(cfg["trial"]["levels"])

    if p_correct is None:
        n_choices = int((cfg.get("test") or {}).get("n_choices", 3))
        lowest = min(1.0 / n_choices + 0.05, 0.98)
        span = 0.98 - lowest
        steps = max(len(levels) - 1, 1)
        p_correct = {
            level: lowest + span * index / steps
            for index, level in enumerate(levels)}
    else:
        missing = [level for level in levels if level not in p_correct]
        if missing:
            raise ValueError(
                f"`p_correct` has no entry for the level(s) {missing}.")
        invalid = {
            level: p_correct[level] for level in levels
            if not 0 <= float(p_correct[level]) <= 1}
        if invalid:
            raise ValueError(
                f"Every value of `p_correct` must be between 0 and 1, but "
                f"got {invalid}.")

    rng = random.Random(seed)
    # `current_level` is the level of the trial until `update` is called
    staircase.run(
        lambda screen: rng.random() < float(p_correct[staircase.current_level]))
    return staircase
