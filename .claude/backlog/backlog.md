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

5. ~~**`stimuli_handler=None`, the documented default of `NAFC`, `ABX` and `DragAndDropMUSHRA`, can never work.**~~
   Closed 2026-12-14 on `require-stimuli-handler`: `stimuli_handler` is a required keyword argument of `NAFC`, `ABX`, `DragAndDropMUSHRA` and also `ScaleTest`, which had the same fallback. An explicit `None` raises a `TypeError` from `require_stimuli_handler()` in `whispy/ui/base.py`, before the window is built, that names the UI and tells the caller to pass `build_stimuli_handler(config, stimuli_dir)`. `tests/test_required_stimuli_handler.py` asserts the message for all four classes. The docstring examples of `ExperimentScheduler` and `Staircase` now build a handler.

6. ~~**The full experiments check and load the stimuli only after the welcome and consent screens, so a bad stimulus set fails with a participant already seated.**~~
   Closed 2026-12-14 on `check-before-welcome`: in all four full experiments the welcome and consent cells moved below the setup, the screen building and the staircase dry run, so no window is open while the config and the stimuli are checked; the `try`/`host.close()` guards of those cells are gone and a new section says so. With one WAV in three missing, each old notebook stopped after the welcome and consent screens and each new one stops in its first code cell. `tests/test_notebooks.py` holds the cell order. Needs a person: one run of each notebook from start to end.

7. ~~**`building_block_scale_testing.ipynb` holds the whole notebook twice, so "Run All" runs the experiment twice and saves two files.**~~
   Closed 2026-12-13 on `screen-building-in-package`: the cells `st01` to `st12` are deleted, so the notebook holds each step once.

8. ~~**`full_experiment_scale_testing.ipynb` ignores the config's `output:` key: it builds `SoundDevice(...)` directly.**~~
   Closed 2026-12-14 on `check-before-welcome`: the setup cell uses `build_stimuli_handler(config_path, stimuli_dir, loop=False)` and prints the output backend; the intro table and the stimuli text match the building block's. With `output: osc` the cell builds an `OSCHandler`.

9. ~~**The welcome text of `full_experiment_abx.ipynb` repeats one paragraph four times.**~~
   Closed 2026-12-14 on `check-before-welcome`: the welcome text was rewritten with the cell move; the paragraph appears once.

10. ~~**On a 1920 x 1080 monitor the N-AFC screen is 5 px taller than the fullscreen window, so the progress bar touches the bottom edge and a shared window can leave fullscreen.**~~
   Closed 2026-12-14 on `nafc-fits-fullscreen`: the top offset (`content_top_share` of the free height) and the 24 px drop of the progress bar were computed independently, so with a share above about 0.87 they took more than the free height. `_BaseUIWindow._resolve_vertical_offsets()` now gives both, and the drop takes only what the top offset leaves; `NAFC`, `ABX` and `ScaleTest` use it. The repro prints a content minimum height of 1080 and `fullscreen: True`; on simulated 800 x 800, 1280 x 720 and 1366 x 768 screens N-AFC and `ScaleTest` now fit exactly. `tests/test_fullscreen_fit.py` holds the rule and the fit of the three UIs. Not checked on a real monitor, and the owner judged on 2026-12-14 that the problem is too small to need it: the 5 px show only where nothing reserves screen space (no menu bar, Dock, taskbar or panel) and the screen height is below about 1340 px. On macOS with a visible menu bar the fullscreen window is taller than the layout height (1169 against 1130 px on the built-in display), so the 5 px never showed there, before or after the fix.
   Repro: `.claude/backlog/repro/item-10/nafc_fullscreen_height.py`, run from the repo root with `conda run -n whispy python`.

11. **A fullscreen test window is laid out for the screen's available height, not for the height it really has.**
   Source: session fixing item 10, 2026-12-14, comparing the real monitors of the development Mac with the sizes the UIs use.
   `_BaseUIWindow._resolve_window_size()` takes the fullscreen size from `_target_screen_size()`, which returns `availableGeometry()` (the screen without menu bar, Dock or taskbar), and the window is then shown with `showFullScreen()`, which covers the whole screen. On the built-in display of the development Mac that is 1800 x 1130 for the layout and 1800 x 1169 for the window; on the external monitor 3008 x 1662 and 3008 x 1692. `NAFC`, `ABX` and `ScaleTest` take `content_area_size`, `content_top_share` and the font and button scale from the smaller height, so the content is about 3 % smaller than configured and the extra height all goes below the content. Read from the code and the two screen sizes; not measured in a real fullscreen window, and only a person can say whether it is visible.
   Done when: for `window_size: fullscreen` the layout height equals the height of the fullscreen window on the target screen, a headless test holds that with a screen whose available height is smaller than its height, and a person has looked at one test screen on macOS.
