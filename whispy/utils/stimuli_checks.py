"""Load-time checks of a stimulus set.

One place holds the rules a stimulus set must meet (every file exists and
holds samples, is complete, no clipping, one sampling rate, every id an
experiment uses is defined):

- :func:`_load_audio_stimuli` reads the WAVs of a ``SoundDevice:`` block and
  collects every problem instead of stopping at the first one.
  ``whispy.interfaces.SoundDevice`` loads its stimuli through it, so the
  handler and the pre-flight check can never disagree.
- :func:`_check_osc_block` does the same for an ``OSCHandler:`` block (every
  entry has a valid ``address``, ``args`` and ``stop_args`` are lists);
  ``whispy.interfaces.OSCHandler`` builds its messages from its result.
- :func:`_find_stimulus_id` finds an id among the defined ones. ``play`` of
  both handlers and the pre-flight check use it, so an id that the check
  calls defined is one that plays.
- :func:`_check_output_device` asks the current output device whether it can
  play the loaded files.
- :func:`check_stimuli` is the pre-flight check the notebooks run before a
  participant is seated. It prints a report and says whether the set is ready.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import numpy as np
import pyfar as pf
from pythonosc.osc_message_builder import BuildError, OscMessageBuilder

from .config import read_config


@dataclass
class _AudioStimulus:
    """One entry of a ``SoundDevice:`` block after trying to load its file."""

    stimulus_id: Any
    file: Optional[str] = None
    signal: Optional[pf.Signal] = None
    sampling_rate: Optional[float] = None
    peak: Optional[float] = None
    missing: bool = False
    empty: bool = False
    cut_off: bool = False

    @property
    def clips(self) -> bool:
        """Whether the file reaches or exceeds full scale."""
        return self.peak is not None and self.peak >= 1


def _wav_header_frames(path: Path) -> Optional[int]:
    """Return the frame count a WAV's ``data`` chunk header declares.

    ``soundfile`` (and so ``pyfar``) quietly reads only the frames present in
    a file that was cut off during a copy, and its own frame count follows
    what is present, not what the header declares. This reads the RIFF
    chunks directly.

    Returns
    -------
    int or None
        The declared frame count, or ``None`` if the file is no plain RIFF
        WAV or its header gives no usable size (``RF64``, a streaming
        placeholder size), so that nothing can be compared.
    """
    try:
        with open(path, "rb") as file:
            if file.read(4) != b"RIFF":
                return None
            file.seek(8)
            if file.read(4) != b"WAVE":
                return None
            block_align = None
            while True:
                header = file.read(8)
                if len(header) < 8:
                    return None
                chunk_id = header[:4]
                size = int.from_bytes(header[4:], "little")
                if chunk_id == b"fmt " and size >= 14:
                    fmt = file.read(14)
                    block_align = int.from_bytes(fmt[12:14], "little")
                    file.seek(size - 14 + (size % 2), 1)
                elif chunk_id == b"data":
                    if not block_align or size == 0xFFFFFFFF:
                        return None
                    return size // block_align
                else:
                    file.seek(size + (size % 2), 1)
    except OSError:
        return None


def _cut_off_problem(path: Path, signal: pf.Signal) -> Optional[str]:
    """Describe a WAV that holds fewer frames than its header declares.

    Returns ``None`` for a complete file, else one report line without the
    stimulus id.
    """
    declared = _wav_header_frames(path)
    read = signal.n_samples
    if declared is None or read >= declared:
        return None
    rate = signal.sampling_rate
    return (f"{path.name} is cut off: it holds {read} of the {declared} "
            f"samples its header declares ({read / rate:.3f} s of "
            f"{declared / rate:.3f} s); copy the file again")


def _load_audio_stimuli(
        sound: Any, base_dir) -> Tuple[List[_AudioStimulus], List[str]]:
    """Load the files of a ``SoundDevice:`` block and collect all problems.

    Parameters
    ----------
    sound : dict
        The ``SoundDevice:`` block: stimulus id -> ``{file: ...}``.
    base_dir : str or os.PathLike
        Folder holding the files.

    Returns
    -------
    entries : list of _AudioStimulus
        One entry per stimulus id, in config order. ``signal`` is ``None``
        for a file that could not be loaded or holds no samples.
    problems : list of str
        One readable line per problem: a malformed entry, a missing or
        unreadable file, a file without samples, a file cut off before the
        end its header declares, a clipping file
        (``max(abs(sample)) >= 1``), and mixed sampling rates. Empty if the
        set is fine.
    """
    entries: List[_AudioStimulus] = []
    problems: List[str] = []

    if not isinstance(sound, dict) or not sound:
        return entries, ["no stimuli are defined under SoundDevice:"]

    folder = Path(base_dir)
    for stimulus_id, spec in sound.items():
        entry = _AudioStimulus(stimulus_id)
        entries.append(entry)

        if not isinstance(spec, dict) or not spec.get("file"):
            problems.append(f"id {stimulus_id!r}: needs a `file:` entry")
            continue
        entry.file = str(spec["file"])

        path = folder / entry.file
        if not path.is_file():
            entry.missing = True
            problems.append(f"id {stimulus_id!r}: file not found -> {path}")
            continue

        try:
            signal = pf.io.read_audio(path)
        except Exception as error:  # an unreadable file is a problem to report
            problems.append(
                f"id {stimulus_id!r}: could not read {path} ({error})")
            continue

        if signal.time.size == 0:
            # nothing to play and no peak to compute: report it, go on
            entry.empty = True
            problems.append(
                f"id {stimulus_id!r}: {entry.file} has no samples")
            continue

        entry.signal = signal
        entry.sampling_rate = signal.sampling_rate
        entry.peak = float(np.max(np.abs(signal.time)))
        if entry.clips:
            problems.append(
                f"id {stimulus_id!r}: {entry.file} clips "
                f"(peak={entry.peak:.3f}, must be < 1)")
        cut_off = _cut_off_problem(path, signal)
        if cut_off:
            entry.cut_off = True
            problems.append(f"id {stimulus_id!r}: {cut_off}")

    rates = sorted({e.sampling_rate for e in entries
                    if e.sampling_rate is not None})
    if len(rates) > 1:
        problems.append(
            "mixed sampling rates: "
            + ", ".join(f"{rate:g} Hz" for rate in rates)
            + " (all stimuli must share one)")

    return entries, problems


def _used_stimulus_ids(cfg: Any) -> List[Tuple[Any, str]]:
    """Collect the stimulus ids an experiment config uses.

    Reads every block that names stimuli, whichever of them the config has:
    ``pairs:`` (ABX: ``a``/``b``), ``experiment:`` as a list of blocks
    (MUSHRA, scale testing: each section's ``reference``/``test``) and
    ``trial:`` (staircase: ``standard``/``levels``).

    Returns
    -------
    list of (id, where)
        Each id once, in config order, with a short description of the first
        place that uses it (for the report). Empty values are left out; see
        :func:`_empty_stimulus_ids`.
    """
    return _collect_stimulus_ids(cfg)[0]


def _empty_stimulus_ids(cfg: Any) -> List[str]:
    """Describe each place where the config needs a stimulus id but has none.

    An empty value (``a:`` with nothing after it, or a ``~`` in a list) is
    ``None`` in YAML, and a ``None`` id plays nothing: the participant hears
    a silent interval. Only a MUSHRA or scale testing section's
    ``reference`` may be empty (it means "no reference").

    Returns
    -------
    list of str
        One description per empty place, in config order (for the report).
    """
    return _collect_stimulus_ids(cfg)[1]


def _collect_stimulus_ids(cfg: Any) -> Tuple[List[Tuple[Any, str]],
                                               List[str]]:
    """Walk the config once for :func:`_used_stimulus_ids` and
    :func:`_empty_stimulus_ids`."""
    found: List[Tuple[Any, str]] = []
    empty: List[str] = []
    seen = set()

    def add(stimulus_id: Any, where: str) -> None:
        if stimulus_id is None:
            return
        key = repr(stimulus_id)
        if key not in seen:
            seen.add(key)
            found.append((stimulus_id, where))

    def add_all(ids: Any, where: str) -> None:
        if isinstance(ids, (list, tuple)):
            for number, stimulus_id in enumerate(ids, start=1):
                if stimulus_id is None:
                    empty.append(f"{where} has an empty item {number}")
                add(stimulus_id, where)
        else:
            add(ids, where)

    if not isinstance(cfg, dict):
        return found, empty

    pairs = cfg.get("pairs")
    if isinstance(pairs, list):
        for number, pair in enumerate(pairs, start=1):
            if isinstance(pair, dict):
                where = f"pair {pair.get('name', pair)!r}"
                for key in ("a", "b"):
                    if pair.get(key) is None:
                        empty.append(
                            f"pair {number} under `pairs:` has an empty "
                            f"`{key}:`")
                    add(pair.get(key), where)

    experiment = cfg.get("experiment")
    if isinstance(experiment, list):
        for block in experiment:
            items = block.get("block") if isinstance(block, dict) else None
            for item in items if isinstance(items, list) else []:
                section = item.get("section") if isinstance(item, dict) \
                    else None
                if isinstance(section, dict):
                    where = f"section {section.get('section_name', '?')!r}"
                    add(section.get("reference"), where)
                    add_all(section.get("test"), f"{where} `test:`")

    trial = cfg.get("trial")
    if isinstance(trial, dict):
        if "standard" in trial and trial["standard"] is None:
            empty.append("`trial.standard` is empty")
        add(trial.get("standard"), "trial.standard")
        add_all(trial.get("levels"), "trial.levels")

    return found, empty


@dataclass
class _OSCBlock:
    """An ``OSCHandler:`` block after checking it, ready to send from.

    ``stimuli`` maps each valid stimulus id to its entry, with ``address``
    a string and ``args`` a list. ``problems`` lists everything that is
    wrong; an id with a problem is left out of ``stimuli``.
    """

    stimuli: Dict[Any, Dict[str, Any]] = field(default_factory=dict)
    stop_address: Optional[str] = None
    stop_args: List[Any] = field(default_factory=list)
    problems: List[str] = field(default_factory=list)


def _osc_address_problem(address: Any) -> Optional[str]:
    """Why ``address`` is not a usable OSC address, or ``None``."""
    if not isinstance(address, str) or not address.startswith("/"):
        return (f"must be a text that starts with '/', like '/whispy/play', "
                f"not {address!r}")
    return None


def _osc_args(value: Any) -> Tuple[List[Any], Optional[str]]:
    """``value`` as a list of OSC arguments, and why it is not one, or None.

    ``None`` (key missing or empty) is no argument. One value is one
    argument: ``args: 1`` sends ``[1]`` and ``args: left`` sends
    ``['left']``, never the characters of the text.
    """
    if value is None:
        return [], None
    args = list(value) if isinstance(value, (list, tuple)) else [value]
    builder = OscMessageBuilder(address="/check")
    try:
        for arg in args:
            builder.add_arg(arg)
        builder.build()
    except (ValueError, TypeError, BuildError):
        return [], (f"must be a list of numbers, texts or true/false, "
                    f"not {value!r}")
    return args, None


def _check_osc_block(osc: Any) -> _OSCBlock:
    """Check an ``OSCHandler:`` block and collect every problem.

    The one place that holds the OSC rules: ``OSCHandler`` sends from the
    result and ``check_stimuli`` reports its problems, so the handler and
    the pre-flight check can never disagree.

    Rules: every entry under ``stimuli:`` is a mapping with an ``address``
    that starts with ``/``; ``args`` and ``stop_args`` are a list of
    values OSC can send, or one such value, which becomes a one-item list;
    ``stop_address``, if set, follows the address rule. An empty
    ``stimuli:`` is not a problem here (a caller decides).
    """
    block = _OSCBlock()
    if not isinstance(osc, dict):
        block.problems.append("`OSCHandler:` must be a block of keys")
        return block

    stop_address = osc.get("stop_address")
    if stop_address is not None:
        why = _osc_address_problem(stop_address)
        if why:
            block.problems.append(f"stop_address {why}")
        else:
            block.stop_address = stop_address
    block.stop_args, why = _osc_args(osc.get("stop_args"))
    if why:
        block.problems.append(f"stop_args {why}")

    stimuli = osc.get("stimuli", {})
    if not isinstance(stimuli, dict):
        block.problems.append(
            "`stimuli:` must map each stimulus id to an entry with an "
            f"`address:`, not {stimuli!r}")
        return block

    for stimulus_id, entry in stimuli.items():
        if not isinstance(entry, dict) or "address" not in entry:
            block.problems.append(
                f"id {stimulus_id!r}: needs an `address:` entry")
            continue
        entry_problems = []
        why = _osc_address_problem(entry["address"])
        if why:
            entry_problems.append(f"id {stimulus_id!r}: address {why}")
        args, why = _osc_args(entry.get("args"))
        if why:
            entry_problems.append(f"id {stimulus_id!r}: args {why}")
        if entry_problems:
            block.problems.extend(entry_problems)
        else:
            block.stimuli[stimulus_id] = {**entry, "args": args}
    return block


def _find_stimulus_id(stimulus_id: Any, defined: Iterable[Any]) -> Any:
    """Return the defined id that a used id stands for.

    The one lookup rule for every backend: the id itself, then its text form,
    since a config can hold ``"1"`` in one block and ``1`` in another.

    Raises
    ------
    KeyError
        If neither is defined.
    """
    defined = list(defined)
    for candidate in (stimulus_id, str(stimulus_id)):
        if candidate in defined:
            return candidate
    raise KeyError(f"no stimulus with the id {stimulus_id!r} is defined")


def _is_defined(stimulus_id: Any, defined: Iterable[Any]) -> bool:
    """Whether a used id resolves to a defined stimulus."""
    try:
        _find_stimulus_id(stimulus_id, defined)
    except KeyError:
        return False
    return True


def _check_output_device(entries: Iterable[_AudioStimulus]) -> List[str]:
    """Ask the current output device whether it can play the loaded files.

    Prints the name of the device. Nothing is played: PortAudio is only asked
    about each combination of channels and sampling rate, in the sample
    format that ``sounddevice.play`` uses.

    Returns
    -------
    list of str
        One line per combination the device refuses, or one line if there is
        no output device. Empty if everything can be played, and also if the
        question itself fails for another reason: that is printed, but it is
        no reason to stop an experiment.
    """
    formats: Dict[Tuple[int, float], List[Any]] = {}
    for entry in entries:
        if entry.signal is not None:
            key = (entry.signal.time.shape[0], entry.sampling_rate)
            formats.setdefault(key, []).append(entry.stimulus_id)
    if not formats:
        return []

    hint = ("choose another output device in the system settings and restart "
            "the kernel")
    problems: List[str] = []
    try:
        import sounddevice as sd

        try:
            device = sd.query_devices(kind="output")
        except (sd.PortAudioError, ValueError) as error:
            return [f"there is no output device to play the stimuli "
                    f"({error}): {hint}"]
        name, most = device["name"], device["max_output_channels"]
        print(f"\n  Output device: {name} ({most} channels)")

        for (channels, rate), ids in formats.items():
            try:
                sd.check_output_settings(
                    channels=channels, samplerate=rate, dtype="float32")
            except sd.PortAudioError as error:
                problems.append(
                    f"id {', '.join(map(repr, ids))}: the output device "
                    f"{name!r} ({most} channels) cannot play {channels} "
                    f"channel(s) at {rate:g} Hz ({error}): {hint}, or "
                    "convert the files")
    except Exception as error:
        print(f"\n  The output device could not be checked "
              f"({type(error).__name__}: {error}). Listen to the stimuli "
              "before the experiment.")
    return problems


def check_stimuli(
        config,
        stimuli_dir=None,
        *,
        required_ids: Optional[Iterable[Any]] = None,
        strict: bool = False) -> bool:
    """Pre-flight check of an experiment's stimulus set; prints a report.

    Run it before a participant is seated. It follows the config's
    ``output:`` key like ``whispy.interfaces.build_stimuli_handler``:

    - ``output: sounddevice`` (default): every file under ``SoundDevice:``
      exists in ``stimuli_dir``, can be read, holds samples, is not cut off
      before the end its header declares, does not clip
      (``max(abs(sample)) < 1``), and all files share one sampling rate.
      The current output device must exist and accept the channels and the
      sampling rate of every file.
    - ``output: osc``: every entry under ``OSCHandler.stimuli`` has an
      ``address`` that starts with ``/``, and ``args`` and ``stop_args`` are
      values OSC can send (the rules ``OSCHandler`` loads with). There are
      no files to check, and no output device is asked.

    In both cases every stimulus id the experiment uses must be defined for
    the selected backend. The used ids are read from the config's
    ``pairs:`` (ABX), ``experiment:`` (MUSHRA, scale testing) and ``trial:``
    (staircase) blocks. An empty id there (``a:`` or ``standard:`` with no
    value, or ``~`` in a list) is a problem too, since it plays nothing;
    only a section's ``reference`` may be empty.

    Parameters
    ----------
    config : str, os.PathLike or dict
        The combined experiment config (path or already-loaded dict).
    stimuli_dir : str or os.PathLike, optional
        Folder holding the WAVs. Required for ``output: sounddevice``.
    required_ids : iterable, optional
        The stimulus ids the experiment uses. Overrides the ids read from
        the config, for an experiment that builds its trials another way.
    strict : bool, optional
        If ``True``, raise a ``ValueError`` listing the problems instead of
        returning ``False``, so a notebook's "Run All" stops before the
        experiment starts. The default is ``False``.

    Returns
    -------
    bool
        ``True`` if no problem was found.

    Raises
    ------
    ValueError
        If ``strict`` is ``True`` and a problem was found.

    Examples
    --------
    .. code-block:: python

        from whispy.utils import check_stimuli

        check_stimuli('../configs/abx.yml', 'demo_stimuli/abx', strict=True)
    """
    cfg = read_config(config)
    if not isinstance(cfg, dict):
        cfg = {}
    output = str(cfg.get("output", "sounddevice")).strip().lower()

    problems: List[str] = []
    defined: List[Any] = []
    block_name = "SoundDevice:"

    if output == "sounddevice":
        sound = cfg.get("SoundDevice")
        if stimuli_dir is None:
            problems.append(
                "no stimuli_dir given: pass the folder holding the WAVs")
        elif not isinstance(sound, dict) or not sound:
            problems.append("no stimuli are defined under SoundDevice:")
        else:
            defined = list(sound)
            folder = Path(stimuli_dir)
            print(f"Checking {len(sound)} stimuli in {folder.resolve()}\n")
            entries, file_problems = _load_audio_stimuli(sound, folder)
            problems.extend(file_problems)
            for entry in entries:
                label = f"  {str(entry.stimulus_id):>12}  "
                if entry.missing:
                    print(f"{label}MISSING   {entry.file}")
                elif entry.empty:
                    print(f"{label}EMPTY   {entry.file}")
                elif entry.signal is None:
                    print(f"{label}UNREADABLE   {entry.file or ''}")
                else:
                    flag = "  <-- CLIPPING" if entry.clips else ""
                    if entry.cut_off:
                        flag += "  <-- CUT OFF"
                    duration = entry.signal.n_samples / entry.sampling_rate
                    print(f"{label}{entry.sampling_rate:g} Hz  "
                          f"{duration:.3f} s  peak={entry.peak:.3f}  "
                          f"{entry.file}{flag}")
            problems.extend(_check_output_device(entries))

    elif output == "osc":
        block_name = "OSCHandler.stimuli:"
        osc = cfg.get("OSCHandler")
        osc_stimuli = osc.get("stimuli") if isinstance(osc, dict) else None
        if not isinstance(osc_stimuli, dict) or not osc_stimuli:
            problems.append("no stimuli are defined under OSCHandler.stimuli:")
        else:
            defined = list(osc_stimuli)
            checked = _check_osc_block(osc)
            problems.extend(checked.problems)
            print(f"Checking {len(osc_stimuli)} OSC stimuli "
                  "(output: osc, no files to check)\n")
            for stimulus_id in osc_stimuli:
                label = f"  {str(stimulus_id):>12}  "
                entry = checked.stimuli.get(stimulus_id)
                if entry is None:
                    print(f"{label}INVALID")
                else:
                    args = f"  args={entry['args']}" if entry["args"] else ""
                    print(f"{label}{entry['address']}{args}")

    else:
        problems.append(
            f"unknown output backend {output!r}: "
            "expected 'sounddevice' or 'osc'")

    if required_ids is not None:
        used = [(stimulus_id, "required_ids")
                for stimulus_id in required_ids]
    else:
        used, empty = _collect_stimulus_ids(cfg)
        problems.extend(
            f"{where}, which plays nothing: give it a stimulus id"
            for where in empty)

    if defined:
        for stimulus_id, where in used:
            if not _is_defined(stimulus_id, defined):
                problems.append(
                    f"{where} uses id {stimulus_id!r}, "
                    f"which is not defined under {block_name}")

    print()
    if problems:
        print("NOT ready - fix these before running:")
        for problem in problems:
            print("  -", problem)
        if strict:
            raise ValueError(
                "The stimulus set is not ready:\n"
                + "\n".join(f"  - {problem}" for problem in problems))
        return False

    if used:
        print(f"All good: the stimuli are fine and all {len(used)} "
              "stimulus ids the experiment uses are defined.")
    else:
        print("All good: the stimuli are fine. (The config names no "
              "stimulus ids in pairs:/experiment:/trial:, so the ids were "
              "not checked.)")
    return True
