# Backlog

The ranked to-do list of this project. The `agent-workflow:backlog` skill says how it works; this file holds only the items.
Numbers are never reused. Closed items are struck through; long ones move to `closed/item-NN.md` beside this file.

## The list

<!-- Items start here. The first one added is 1. -->

1. **The staircase's adaptive rule is untested: a wrong step, reversal or stop would pass the suite and change every threshold.**
   Source: workflow setup, 2026-12-01, reading `tests/`.
   `tests/test_staircase.py` has 3 tests and 5 asserts; they check that a run returns a non-empty DataFrame, that `after_trial` is called once per trial, and that the autosaved file has as many rows as the history. None asserts a `level_index`, `step` or `reversal` value or the stopping condition, and `update(` appears in 0 lines of `tests/` (`grep -c "update(" tests/*.py`).
   Done when: tests feed a scripted correct/incorrect sequence and assert `level_index`, `step` and `reversal` for every trial and the trial at which the run stops, for the rule in `configs/staircase_n_afc.yml` and for one other up/down rule, plus the load-time rejection of a negative `start_index`.

2. **`ExperimentScheduler` has no test of its own: randomization, block and section flags, progress and screen splitting are unchecked, and they decide which stimuli a results row belongs to.**
   Source: workflow setup, 2026-12-01, reading `tests/`.
   `ExperimentScheduler` appears in 2 lines of `tests/` (`test_experiment_host.py:115`, `test_playback_stop.py:79`), both of which only take the first screen of the demo config. Nothing asserts `block_changed`, `section_changed`, `progress`, the split above `max_conditions_per_gui` (7), or that every condition appears exactly once.
   Done when: tests build schedules from small inline `experiment:` dicts and assert, with and without `randomize_conditions`, that each condition appears exactly once, that the flags and `progress` are right on every screen, and that a section of 8 conditions becomes two screens.

3. **Keyboard handling is untested in every test UI, although a participant can answer and submit with keys alone.**
   Source: workflow setup, 2026-12-01, reading `tests/`.
   `eventFilter`, `_on_key` and `QKeyEvent` appear in 0 lines of `tests/`. The tests drive `_on_play_clicked` and `_on_submit_clicked` directly, so the application-level key filter (N-AFC `1`-`9` and Enter; ABX `A`/`B`/`X`, `1`/`2`/`3`, arrows, Enter; ScaleTest Space or `P`, Enter; MUSHRA `R`) and its removal in `unblock()` and `closeEvent` are never run.
   Done when: for each of the four UIs a headless test sends key events through the application, asserts the same state as the click handlers produce, and asserts that after `unblock()` a key no longer reaches the finished trial when a second trial shares the host.

4. **Config and handler loading is untested: `load_design`, `build_stimuli_handler` and `OSCHandler` appear in 0 lines of `tests/`.**
   Source: workflow setup, 2026-12-01, reading `tests/`.
   These are what a researcher meets first when a YAML is wrong. Unchecked: `load_design` merging a `ui:` block over `design.yml` and ignoring `None`; `build_stimuli_handler` picking the backend from `output:`; `SoundDevice` raising `ValueError` for a clipping file and for mixed sampling rates; `OSCHandler.stop()` with and without `stop_address`.
   Done when: tests cover each of those cases with small WAVs written to `tmp_path` and a stubbed OSC client, with no sound device.

5. **`stimuli_handler=None`, the documented default of `NAFC`, `ABX` and `DragAndDropMUSHRA`, can never work.**
   Source: workflow setup, 2026-12-01.
   The three constructors fall back to `SoundDevice()` (`n_afc.py:99`, `abx.py:97`, `drag_and_drop_mushra.py:108`), and `SoundDevice()` without arguments raises `ValueError: SoundDevice needs a stimuli config: pass stimuli=<path or dict> ...` (run `python -c "from whispy.interfaces import SoundDevice; SoundDevice()"` in `whispy-dev`). The signature says `Optional[...] = None`, so the default promises something it cannot do.
   Done when: the argument is required, or the fallback raises an error that names the UI and tells the caller to pass `build_stimuli_handler(config, stimuli_dir)`; a test asserts the message.
