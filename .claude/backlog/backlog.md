# Backlog

The ranked to-do list of this project. The `agent-workflow:backlog` skill says how it works; this file holds only the items.
Numbers are never reused. Closed items are struck through; long ones move to `closed/item-NN.md` beside this file.

## The list

<!-- Items start here. The first one added is 1. -->

1. ~~**The staircase's adaptive rule is untested: a wrong step, reversal or stop would pass the suite and change every threshold.**~~
   Closed 2026-12-14 on `staircase-rule-tests`: `tests/test_staircase.py` asserts `level_index`, `level`, `step` and `reversal` for every trial of hand-made tracks and the trial at which the run stops, for the rule in `configs/staircase_n_afc.yml` (stop at `max_reversals` and at `max_trials`) and for a 2-up/3-down rule, plus the threshold and the load-time rejection of a `start_index` outside the levels.

2. ~~**`ExperimentScheduler` has no test of its own: randomization, block and section flags, progress and screen splitting are unchecked, and they decide which stimuli a results row belongs to.**~~
   Closed 2026-12-14 on `staircase-rule-tests`: `tests/test_experiment_scheduler.py` builds schedules from inline `experiment:` lists and asserts, with and without randomization, that each condition appears exactly once, the flags and `progress` on every screen, and the split of 8 conditions into two screens.
   The tests found a defect, fixed on the same branch: `section_changed` was `not block_changed` on every screen after the first, so the second screen of a split section said `True` (`experiment_scheduler.py:203` used `section`, the section dict, where `section_changed` was meant). The flag is written to the MUSHRA results.

3. ~~**Keyboard handling is untested in every test UI, although a participant can answer and submit with keys alone.**~~
   Closed 2026-12-14 on `staircase-rule-tests`: `tests/test_keyboard.py` sends key events through the application to N-AFC, ABX, ScaleTest and MUSHRA, asserts the state the click handlers produce and the gates on Enter, and asserts that a finished trial gets no key after `unblock()` (a second trial shares the host) and after its window closes.

4. ~~**Config and handler loading is untested: `load_design`, `build_stimuli_handler` and `OSCHandler` appear in 0 lines of `tests/`.**~~
   Closed 2026-12-14 on `staircase-rule-tests`: `tests/test_config.py` covers `read_config` and `load_design` (merge, `None` ignored, overrides from a file, another design file); `tests/test_stimuli_handlers.py` covers `build_stimuli_handler` for both values of `output:` and its load-time errors, and `OSCHandler` with a recording client (play, `stop()` with and without `stop_address`, defaults, load-time errors). The `SoundDevice` file rules were covered on 2026-12-08 in `tests/test_stimuli_checks.py`.

5. **`stimuli_handler=None`, the documented default of `NAFC`, `ABX` and `DragAndDropMUSHRA`, can never work.**
   Source: workflow setup, 2026-12-01.
   The three constructors fall back to `SoundDevice()` (`n_afc.py:99`, `abx.py:97`, `drag_and_drop_mushra.py:108`), and `SoundDevice()` without arguments raises `ValueError: SoundDevice needs a stimuli config: pass stimuli=<path or dict> ...` (run `python -c "from whispy.interfaces import SoundDevice; SoundDevice()"` in `whispy-dev`). The signature says `Optional[...] = None`, so the default promises something it cannot do.
   Done when: the argument is required, or the fallback raises an error that names the UI and tells the caller to pass `build_stimuli_handler(config, stimuli_dir)`; a test asserts the message.

6. **The full experiments check and load the stimuli only after the welcome and consent screens, so a bad stimulus set fails with a participant already seated.**
   Source: moving `check_stimuli` into the package, 2026-12-08, reading the notebooks.
   In all four `full_experiment_*.ipynb` the setup cell (`check_stimuli(...)`, then the handler) comes after the welcome cell and the consent cell, so "Run All" shows two screens to the participant before a missing or clipping file stops the run. The setup cell now closes the host on an error, but the session is still lost.
   Done when: every full experiment reads its config, runs `check_stimuli(..., strict=True)` and builds the handler before the welcome cell opens the `ExperimentHost`, and the notebook text says so.

7. ~~**`building_block_scale_testing.ipynb` holds the whole notebook twice, so "Run All" runs the experiment twice and saves two files.**~~
   Closed 2026-12-13 on `screen-building-in-package`: the cells `st01` to `st12` are deleted, so the notebook holds each step once.

8. **`full_experiment_scale_testing.ipynb` ignores the config's `output:` key: it builds `SoundDevice(...)` directly.**
   Source: moving `check_stimuli` into the package, 2026-12-08, reading the notebooks.
   The setup cell (id `st01`) calls `SoundDevice(config_path, stimuli_dir, loop=False)` where the building block and the other three full experiments call `build_stimuli_handler(...)`. With `output: osc` the notebook still plays WAVs, while `check_stimuli` in the same cell follows `output:` and checks the OSC entries. The intro table also lists only `SoundDevice:`.
   Done when: the cell uses `build_stimuli_handler(config_path, stimuli_dir, loop=False)` and prints the output backend like the building block, and the intro table and the stimuli text match the building block's.

9. **The welcome text of `full_experiment_abx.ipynb` repeats one paragraph four times.**
   Source: moving `check_stimuli` into the package, 2026-12-08, reading the notebooks.
   In the markdown cell "Welcome the participant" (id `2485ab4a06ba801d`) the paragraph "This cell also opens the **shared experiment window** ..." appears four times; the other full experiments have it once.
   Done when: the paragraph appears once.

10. **On a 1920 x 1080 monitor the N-AFC screen is 5 px taller than the fullscreen window, so the progress bar touches the bottom edge and a shared window can leave fullscreen.**
   Source: session moving the run loops into the package, 2026-12-13, comparing screenshots of each test with and without a host.
   With the shipped `configs/staircase_n_afc.yml` and `window_size: fullscreen`, the minimum height of the N-AFC content is 1085 px on a simulated 1920 x 1080 screen (offscreen Qt). A standalone `NAFC` window stays at 1080 px and cuts the bottom 5 px, so there is no margin below the progress bar. Inside an `ExperimentHost` (every full experiment, and `whispy.run_staircase`) the window grows to 1085 px and reports `isFullScreen() == False`. On a simulated 800 x 800 screen the same happens to N-AFC (811 px) and to `ScaleTest` (803 px). ABX and MUSHRA fit at both sizes. Not checked on a real monitor: only a person can say what the participant sees.
   Done when: the repro prints a content minimum height of at most 1080 and `fullscreen: True` after the trial, a headless test holds that for `NAFC` and `ScaleTest`, and a person has looked at the N-AFC screen on a 1080p monitor.
   Repro: `.claude/backlog/repro/item-10/nafc_fullscreen_height.py`, run from the repo root with `conda run -n whispy python`.
