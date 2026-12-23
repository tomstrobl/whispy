# Backlog

The ranked to-do list of this project. The `agent-workflow:backlog` skill says how it works; this file holds only the items.
Numbers are never reused. Closed items are struck through; long ones move to `closed/item-NN.md` beside this file.

## The list

<!-- Items start here. The first one added is 1. -->

1. ~~**The staircase's adaptive rule is untested: a wrong step, reversal or stop would pass the suite and change every threshold.**~~
   Closed 2026-12-14 on `staircase-rule-tests`: `tests/test_staircase.py` asserts `level_index`, `level`, `step` and `reversal` for every trial of hand-made tracks and the trial at which the run stops, for the rule in `configs/staircase_n_afc.yml` (stop at `max_reversals` and at `max_trials`) and for a 3-up/3-down rule, plus the threshold and the load-time rejection of a `start_index` outside the levels.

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

11. ~~**A fullscreen test window is laid out for the screen's available height, not for the height it really has.**~~
   Dropped 2026-12-14 by the owner, with no change to the code: the effect is too small to work on. For `window_size: fullscreen` the layout takes its size from `availableGeometry()` and the window covers the whole screen, so on macOS the content is about 3 % smaller than configured (1130 against 1169 px on the built-in display of the development Mac).

12. **Bug hunt 2026-12-14 (branch `bug-hunt-2026-12-14`, base `02b3d70`): 56 entries in 3 groups; a fixed one is struck through.**
   Source: bug hunt 2026-12-14-1418.
   13 hunters worked 9 beats (`scheduler`, `staircase` twice, `audio` twice, `ui-shell`, `ui-trials`, `questionnaire`, `results` twice, `io`, `tests` twice).
   Their lenses were: read for the unhandled case, feed it the degenerate, lie to the parser, compare two routes to one answer, move it and shrink it, walk the real-time path, and hold a claim to its check (single-line mutations of `whispy/` against the whole suite).
   Nothing was fixed, and no project source was changed.
   Grades: *reproduced; re-run* means that a hunter ran it and the write-up ran it again at `02b3d70` and got the same result; *reproduced* means that only the hunter ran it; *read only* means that it comes from reading the code and nobody ran it.
   The numbers in an entry are those of the re-run.
   The repro programs are in `.claude/backlog/repro/item-12/`.
   Run each from the repo root as `conda run -n whispy python .claude/backlog/repro/item-12/<file> [section]`; they use the offscreen Qt platform, replace `sounddevice` and the UDP client, and open no window and play no sound.
   A program started as a file can import `whispy` from the editable install: set `PYTHONPATH` to the root of the checkout you want to test.
   The four mutation programs (`tests_mutate.py`, `tests_mutate_2.py`, `staircase_mutate.py`, `ui_shell_mutate.py`) and `audio_mutants.sh` edit files under `whispy/` and restore them: run them only in a clean worktree, never in a checkout with uncommitted work.
   Line numbers are those of `02b3d70`.
   Review 2026-12-14: 44 entries are kept and 12 are dropped. The owner set the rule (drop an entry where the code a fix needs would cost more readability than the bug costs) and an agent applied it. A dropped entry is struck through with its reason.

   **Group A: a participant or a researcher can meet it through the notebooks and the YAML.**

   - ~~**A1. A run whose window is closed or not visible finishes at once and returns, and autosaves, one unanswered row per trial; a staircase counts each of them as a wrong answer.**~~ **DONE** (branch `night/closed-window-ends-run`, 2026-12-14: both routes now raise `whispy.WindowClosedError` with 0 unanswered rows returned or autosaved) [reproduced; re-run]
     Where: `whispy/ui/base.py:493` (`wait_until_closed` returns when the host is not visible), `:535` (`closeEvent` quits the blocked loop), `whispy/runners.py:123` (`_run_screens` takes the return as a completed screen).
     Route 1: `debug=True` and a click on the close button during a trial.
     Route 2: a test cell that is run again after the thank-you cell closed the host.
     ABX with `configs/abx.yml`: 16 rows returned, 0 with an answer, `after_trial` called 16 times, 0 stimuli played; `abx_summary` reports `n=16, n_correct=0, 0.0 %`, CI 0.0 to 19.4, which reads as a real result below chance.
     Staircase: 20 rows, 0 correct, 0 reversals, the track ends at level 12.
     Fix direction: make "the window was closed" a different outcome from "the screen was submitted", so that `_run_screens` and `run_staircase` stop and keep `partial_results`; the submit path and the rule that a `parent` host stays open after a complete run must not move.
     Repro: `ui_shell_checks.py closed_host` and `ui_shell_checks.py reused_host`.
   - ~~**A2. With `test.autoplay: true` the `rt` column of the staircase results includes the whole automatic run-through, and when the participant interrupts the run-through the N-AFC window's own `rt` starts at the screen too.**~~ **DONE** (branch `staircase-autoplay-rt`, 2026-12-23): `run_staircase` saves the window's `rt`, and an interrupted run-through sets the zero point at the interruption; both repros now give the time after the run-through; `tests/test_staircase_rt.py`. [reproduced; re-run]
     Where: `whispy/staircase.py:281` and `:312` (the staircase's own timer), `whispy/runners.py:404-408` (`show_nafc` reads only `correct_bool` from the window), `whispy/ui/n_afc.py:510` (the timer restarts only when the run-through finishes), `:442` (`_on_choice_clicked` cancels the run-through and leaves `_start_time`).
     Two hunters met it from two sides (`staircase`, `ui-trials`).
     3 intervals with the 1 s fallback duration, answer 0.5 s after the run-through: the staircase rows say 4.88 s and 4.70 s, the N-AFC windows say 0.52 s and 0.52 s.
     Finished run-through: window `rt` 0.60 s; run-through interrupted at 2.5 s: window `rt` 2.71 s, in the same column with no mark.
     `CLAUDE.md` says that with autoplay `rt` "starts when the run-through ends".
     Fix direction: `run_staircase` hands the window's `rt` to the staircase (an optional `rt` argument of `update()`, the own timer stays the fallback for a custom `run_trial`), and `_cancel_autoplay` gets one documented zero point for an interrupted run-through; `rt` without autoplay must not move.
     Repro: `staircase_checks.py rt` (about 10 s) and `ui_trials_checks.py autoplayrt`.
   - ~~**A3. A numeric question stores a number that is not the number the participant typed and sees: on a German system `1.000` is stored as 1.0.**~~ **DONE** (branch `night/questionnaire-numeric-locale`, 2026-12-14) [reproduced; re-run, locale `de_DE`]
     Where: `whispy/ui/questionnaire.py:469-470` (`QDoubleValidator`, which follows the system locale) and `:476-477` (`_parse_numeric`: `replace(",", ".")` and `float()`).
     4 of 6 typed inputs go wrong: `1.000` gives 1.0 (expected 1000.0); `1.5` is stored but the validator calls it not acceptable; `12.345,6` is acceptable but counts as not answered, so a required question cannot be passed; `12,345.6` shows as `12,3456` and is stored as 12.3456.
     On an English locale the mirror case (`1,000` gives 1.0) is read only.
     Fix direction: parse with the locale the validator uses (`QLocale.toDouble`), or give the validator one fixed locale and refuse group separators; `is_answered()` must agree with `hasAcceptableInput()`, and `1,5` and `1.5` must both still give 1.5.
     Repro: `questionnaire_checks.py`, section 1.
   - ~~**A4. A held key is read as many presses: with `single_replay` one long press of a number key uses up the participant's only replay, and Space restarts the ScaleTest stimulus on every repeat.**~~ **DONE** (branch `night/key-auto-repeat-ignored`, 2026-12-14): the four filters consume an auto-repeat of a key they own without acting; repro now gives `play_count` 1, next press plays 1, ScaleTest 1 `play()`. [reproduced; re-run for N-AFC and ScaleTest; read only for ABX and MUSHRA]
     Where: `whispy/ui/n_afc.py:603`, `abx.py:604`, `scale_testing.py:929`, `drag_and_drop_mushra.py:299` (`_handle_key_press`; none checks `event.isAutoRepeat()`).
     N-AFC with `single_replay: true`: 1 press and 14 auto-repeats of `1` give `play_count` 2, and the next real press plays 0 times (expected 1).
     ScaleTest: 1 press and 14 repeats of Space give 15 `play()` calls.
     Fix direction: ignore auto-repeat events in the four filters and still consume them; a real second press must still count.
     Repro: `ui_trials_checks.py autorepeat`.
   - ~~**A5. Enter on the "listen first" popup does not dismiss it but opens one more, and the popups stay open after the experiment window closes.**~~ **DONE** (branch `window-fixes`, 2026-12-23) [reproduced; re-run for N-AFC; read only for ABX and ScaleTest]
     Enter closes the open hint, the next Enter submits.
     Partly done (branch `one-popup-per-screen`): one hint at a time, closed with the trial and the window. Left: Enter must close the open hint.
     Where: `whispy/ui/n_afc.py:566-568` (`_show_listen_hint` builds a new `InfoWindow` on every refused submit), `:612` (the application-level filter takes Enter also when the popup has the focus), `whispy/ui/info_window.py:190` (`_orphaned_windows.append(self)`); the same shape at `abx.py:572` and `scale_testing.py:896`.
     One Enter on the test with the gate closed: 1 popup; 4 more Enter on the popup: 2, 3, 4, 5 popups, all at x 699, y 464, so they look like one popup that needs 5 clicks.
     After `host.close()`: 5 popups still visible, 5 entries in `_orphaned_windows`.
     Fix direction: one live hint per trial, the popup takes Enter while it is open, and `unblock()` and `closeEvent` close a trial's popup; the hint must stay non-blocking.
     Repro: `ui_shell_checks.py popup_enter` and `ui_shell_checks.py popup_stack`.
   - ~~**A6. After a kernel interrupt or an error in the middle of a trial the trial stays alive: playback is not stopped, N-AFC autoplay goes on in the closed window, and the next questionnaire loses typed characters.**~~ **DONE** (branch `interrupt-ends-test`, 2026-12-23) [reproduced; re-run]
     Where: `whispy/runners.py:126-130` (`_run_screens`, `except BaseException` closes only the host) and `:418` (`run_staircase`); the trial's `closeEvent` (`n_afc.py:634`, `abx.py:638`, `scale_testing.py:956`, `drag_and_drop_mushra.py:312`) never runs for a trial that lives in a `parent` host; `whispy/ui/base.py:527` (the host has no `stimuli_handler`, so its `closeEvent` stops nothing).
     `handler.stop()` calls after the interrupt: 0 for ABX and 0 for the staircase.
     N-AFC with `autoplay: true`: 3 more `play()` calls in the 3 s after the window closed.
     The trial's key filter stays installed: typing `ab12x` into the first field of the consent questionnaire left `''` after the ABX interrupt (5 `play()` calls) and `'abx'` after the staircase interrupt (2 `play()` calls).
     The `pid_1` to `pid_4` fields are such fields, so a wrong participant id in the file name is possible.
     Fix direction: on the error path end the current trial (cancel timers, stop playback, remove the key filter), for example by letting the host's close end the UI that owns its central widget; `error.partial_results` and the re-raise must not change.
     Done: closing a host ends the trial shown in it (`_end_trial()` in `whispy/ui/base.py`: timers, playback, key filter).
     Needs a person: one interrupt in VS Code.
     Repro: `ui_trials_checks.py interrupt`.
   - ~~**A7. A section that mixes number ids and name ids (`test: [2, 3, anchor]`) plays nothing for the number ids when the conditions are shuffled, which is the default, and the pre-flight check says "All good".**~~ **DONE** (branch `no-silent-playback`, 2026-12-23) [reproduced; re-run]
     The scheduler shuffles positions, so each id keeps its type; the order for a given seed does not change (0 differences in 2000 shuffles of number, name and decimal ids, now a test). `scheduler_mixed_ids_e2e.py`: 0 of 4 tiles silent, ids `[2, 3, 'anchor']`.
     Rank: low, by the owner's review of 2026-12-14; the fix changes the order that a given seed gives.
     Where: `whispy/experiment_scheduler.py:195` (`rng.permutation(conditions)` gives the list one NumPy dtype), `whispy/screens.py:39` (`_plain` keeps the wrong type), `whispy/ui/drag_and_drop_mushra.py:252` (no retry), `whispy/screens.py:263-265` (the `per_stimulus_questions` lookup).
     With the shipped MUSHRA config, stimulus 4 renamed to `anchor`: fixed order 0 of 4 tiles fail; default order 2 of 4 tiles raise `KeyError: '2'` and `KeyError: '3'` and play nothing, and the results hold `'2'`, `'3'` as text.
     Scale testing: 2 of 3 screens get the common `questions:` and not their own, with no error.
     `[1, 2, 0.5]` becomes `[1.0, 2.0, 0.5]`.
     `tests/test_experiment_scheduler.py:50` converts every id with `int(c)`, so the suite cannot see it.
     Fix direction: shuffle indices and not values (`[conditions[i] for i in rng.permutation(n_conditions)]`); this changes the order a given seed gives, so decide if that is acceptable.
     Repro: `scheduler_mixed_ids_e2e.py` and `scheduler_checks.py mixed`.
   - ~~**A8. A repeated id loses an answer without a message: a stimulus that is twice in one MUSHRA section gets the same rating in both rows, and two ScaleTest questions with the same `id` share one answer.**~~ **DONE** (branch `night/mushra-duplicate-ids`, 2026-12-14): MUSHRA rows are read by tile, a repeated question id raises a `ValueError` in `scale_test_screens` and in `ScaleTest`.
     Where: `whispy/ui/drag_and_drop_mushra.py:360-362` (`get_results`: `ratings` is a dict keyed by stimulus id); `whispy/ui/scale_testing.py:193` (`_answers` keyed by `qid`), `:370` (ids taken from the config with no uniqueness check).
     MUSHRA, `test: [2, 3, 2]`, tiles at 0.128, 0.368, 0.608: the rows are `(2, 0.608), (3, 0.368), (2, 0.608)`, so 1 of 3 ratings is wrong.
     A hidden reference (`reference: 1, test: [1, 2, 3]`) is correct in 3 of 3 rows.
     ScaleTest, two questions with `id: quality`: the participant answered 1 of 2, the gate passed, and both rows hold answer 4.
     Fix direction: build the MUSHRA rows by tile position and not by stimulus id, or refuse a duplicate at load time in the scheduler; refuse repeated question ids when the questions are parsed; the result columns must not change.
     Repro: `scheduler_duplicate_ids.py` and `ui_trials_checks.py dupqid`.
   - ~~**A9. A question that `depends_on` a numeric question with an integer value is never shown.**~~ **DONE** (branch `night/questionnaire-numeric-depends-on`, 2026-12-14): `_dependency_satisfied` compares a numeric answer by value; `tests/test_questionnaire.py`; repro section 2 now prints dependent shown `True`.
     Where: `whispy/ui/questionnaire.py:700` (`_dependency_satisfied`), `:711` (`_as_option_text`), `:675` (`_parse_depends_on`).
     The numeric answer is the float `2.0`, compared as the text `"2.0"` with the expected text `"2"`: typed `2`, dependent shown `False`.
     Read only: the dependent row is then saved with `answer: None`, and a `required: true` dependent is skipped by the gate.
     Fix direction: compare numbers as numbers when the controller's answer is numeric; the text comparison for the choice types stays case-insensitive.
     Repro: `questionnaire_checks.py`, section 2.
   - ~~**A10. With descriptive level names `plot_staircase` draws the levels in the order they were first presented, and the threshold line sits on the wrong level.**~~ **DONE** (branch `night/staircase-plot-named-levels`, 2026-12-14) [reproduced; re-run]
     Where: `whispy/utils/plotting.py:303` (the `level` column becomes a matplotlib category axis), `:317` (`ax.axhline(threshold)` puts the mean reversal index on that axis).
     Both staircase notebooks call `plotting.plot_staircase(results, threshold=staircase.threshold())`, and `CLAUDE.md` says that real configs should use descriptive ids.
     Levels `diff_1dB, diff_2dB, diff_4dB, diff_8dB`, `start_index=2`: the y axis from bottom to top is `diff_4dB, diff_2dB, diff_1dB, diff_8dB`.
     `threshold()` is 1.67; the line at y = 1.67 is nearest to the label `diff_1dB`, and the level at that index is `diff_4dB`.
     Fix direction: for non-numeric levels plot `level_index` and label the ticks with the level names in config order; the numeric plot, the reversal markers and the signature must not move.
     Repro: `staircase_plot.py`.
   - ~~**A11. A staircase config whose `trial.levels` contains `trial.standard` loads without an error, and at that level every button is the correct answer.**~~ **DONE** (branch `night/staircase-standard-in-levels`, 2026-12-14): `Staircase.from_config` with the default `build_screen` raises a `ValueError` that names the level (ids compared as text); `tests/test_staircase.py`; repro section `standard` now stops at load time.
     Where: `whispy/staircase.py:163` (`from_config` does not compare the levels with the standard), `whispy/screens.py:275` (`staircase_screen`), `whispy/ui/n_afc.py:691` (`correct_bool` compares stimulus ids).
     `standard: 1`, `levels: [1, 2, 3, 4]`: the screen is `test: [1, 1, 1]`, `correct_bool` is `True` for each of the 3 buttons, and a simulated run that starts there stays there for 20 of 20 trials with 0 reversals and threshold `None`.
     `check_stimuli` does not object.
     Fix direction: `Staircase.from_config` (default `build_screen` only) raises a `ValueError` that names the level; a custom `build_screen` stays free.
     Repro: `staircase_checks.py standard`.
   - ~~**A12. An empty stimulus id (`standard:` or a pair's `a:` with no value) passes the pre-flight check and the screen builder, and the participant then gets silent intervals.**~~ **DONE** (branch `night/empty-stimulus-id-refused`, 2026-12-14) [reproduced; re-run for the check, the builders and `SoundDevice.play(None)`; read only for the UI catching the error]
     Where: `whispy/screens.py:312` (`staircase_screen` tests `key not in trial`, not the value), `abx_screens` (`:101`, the pair check), `whispy/utils/stimuli_checks.py` (`_used_stimulus_ids`).
     `trial.standard:` empty in `configs/staircase_n_afc.yml`: `check_stimuli(strict=True)` prints "All good: ... all 11 stimulus ids the experiment uses are defined", and the first screen is `test: [None, None, 12]`, so the target is the only interval with sound.
     `a:` empty in one ABX pair: "all 1 stimulus ids ... are defined", and the screen is `{'a': None, 'b': 2, 'x': None}`.
     `SoundDevice.play(None)` raises `KeyError: None` at `stimuli_handlers.py:113`, which the UI swallows.
     Fix direction: treat a `None` id as missing in `staircase_screen`, `abx_screens` and the id collection of `check_stimuli`, with a `ValueError` that names the key; the run-time failsafe must not change.
     Repro: `io_checks.py`, sections C, D, G, H.
   - ~~**A13. With `output: osc`, a config that `check_stimuli(strict=True)` calls ready can run a whole trial in which no OSC message is sent, or a wrong one, and a results row is still written.**~~ **DONE** (branches `night/osc-entry-validation`, 2026-12-14, and `no-silent-playback`, 2026-12-23) [reproduced; re-run]
     Where: `whispy/interfaces/stimuli_handlers.py:223` and `:243` (`play` and `_send`, `list(args)`), `:206` (the load check asks only that the key `address` exists), `whispy/utils/stimuli_checks.py:282` (same check), `:180` (`_is_defined` accepts the string form of an id for both backends), `whispy/ui/abx.py:536-542` and `whispy/ui/n_afc.py:459-477` (`_play_stimulus` retries `str(id)` only for `SoundDevice`).
     One ABX trial per config, 3 play clicks: `args: [1]` 3 messages; `args: 1` 0 messages; `args: left` 3 messages with args `['l','e','f','t']`; `address: 1` 0 messages; ids quoted under `OSCHandler.stimuli` and plain numbers in `pairs:` 0 messages.
     All pass the check, the gate passes, and 1 row is written each time.
     Fix direction: validate each OSC entry once at load time in one place that `OSCHandler.__init__` and `check_stimuli` share (`address` a non-empty string, `args` and `stop_args` a list or a scalar wrapped into one), and make the id lookup the same for both backends; a failing `play()` must still never block the participant.
     Repro: `audio_osc_ui.py`, and `audio_checks.py osc` and `audio_checks.py osc_real` for the handler alone.
     First piece done on `night/osc-entry-validation` (2026-12-14): `_check_osc_block` in `whispy/utils/stimuli_checks.py` holds the entry rules, and `OSCHandler.__init__` and `check_stimuli` both run it (`address` and `stop_address` start with `/`, `args` and `stop_args` a list or one value sent as one argument, one `ValueError` with every problem); `args: 1` and `args: left` now send `[1]` and `['left']`, `address: 1` is refused by both.
     Second piece, the id lookup, done on `no-silent-playback`: `_find_stimulus_id` in `whispy/utils/stimuli_checks.py` is the one rule for `play()` of both handlers and `check_stimuli`; ids quoted under `OSCHandler.stimuli` with plain numbers in `pairs:` now send 3 of 3 messages.
   - ~~**A14. The "listen first" popup opens on the `design.yml` monitor, not on the monitor the test runs on.**~~ **DONE** (branch `night/popup-on-test-screen`, 2026-12-14)
     `InfoWindow(screen_of=<window>)` opens on that window's monitor, centered on it, while it is visible; otherwise the popup follows `design.yml` as before. The six callers pass `screen_of=self`. `ui_shell_checks.py popup_screen`: popup on "left" at (701, 466), 0 px inside, before; on "right" at (2303, 288), centered on the host, after. `tests/test_popup_screen.py` checks every caller with two simulated monitors. Needs a person with two real monitors.
   - ~~**A15. An info screen does not wrap a long sentence: its end is cut off at the right and needs a horizontal scroll.**~~ **DONE** (branch `night/info-window-wraps-long-text`, 2026-12-14; 0 px hidden in every `info_long` case, a person still has to look) [reproduced; re-run; how it looks needs a person]
     Where: `whispy/ui/info_window.py:133` (`setWordWrap(False)`), `:195` (`_resize_to_content` caps the visible width and leaves the label at its one-line width), `:238` (`_measure_markdown` takes the width from the unwrapped text and the height from a wrapped document).
     On 1280 x 720 a sentence of 150 characters is 1250 px wide in a 1124 px view (126 px hidden), 242 characters: 924 px hidden; on 1920 x 1080, 242 characters: 348 px hidden.
     The label is also 176 to 233 px high where its one-line layout needs 149 px.
     The shipped `welcome.yml` has short lines; a YAML `>` scalar in `welcome.yml`, `thanks.yml` or `ui.block_message` meets it.
     Fix direction: wrap the label at the available width with a fixed width, and measure width and height from the same layout; a short text must keep its narrow, centered box.
     Repro: `ui_shell_checks.py info_long`.
   - ~~**A16. A mapping for `content_area_size`, or a very large `window_size`, passes the load and raises when the first test screen is built, in a full experiment after welcome and consent.**~~ [reproduced; re-run]
     Closed 2026-12-14 on `night/ui-area-size-failsafe`: a non-pair `content_area_size` fills the window, a `window_size` that is not two finite numbers falls back, a pair larger than the virtual desktop is clamped to it, and a progress `total` beyond Qt's `int` range shows the same fraction on a 0..1000 bar; `degenerate_real` runs all 20 trials for the three values, `tests/test_size_failsafe.py` (10 of 28 cases failed before).
     Where: `whispy/ui/base.py:368` (`_resolve_area_size` catches `TypeError, ValueError, IndexError`, not `KeyError`), `:334` (`_resolve_window_size` catches `TypeError, ValueError`, not `OverflowError`), `:237` (`bar.setRange(0, total)` outside its `try`).
     Through `Staircase.from_config` and `whispy.run_staircase`: `content_area_size: {x: 75, y: 80}` gives `KeyError: 0`; `window_size: [.inf, 600]` and `[1e12, 600]` give `OverflowError`; `content_area_size: "wide"` and `window_size: "big"` fall back and run all 20 trials.
     `build_progress_widget` with `total: 2**31` raises the same `OverflowError`.
     Fix direction: catch `KeyError` and `OverflowError` in the two resolvers and clamp the pixel values before `resize()`; valid values must resolve to the same sizes.
     Repro: `ui_shell_checks.py degenerate_real` and `ui_shell_checks.py degenerate`.
   - ~~**A17. A mistake in a questionnaire config stops the full experiment after the welcome screen, with the fullscreen host left open.**~~ **DONE** (branch `night/questionnaire-config-check`, 2026-12-14: `whispy.ui.check_questionnaire` in each full experiment's setup cell) [reproduced; re-run for the raise and the open host; read only for the notebook cell order and for the `KeyError` of a removed `ui:` key]
     Where: `whispy/ui/questionnaire.py:666` (`Unsupported question type`), the direct `self._ui_cfg[...]` reads (`:121`, `:131`, `:152`, `:202`); in `examples/full_experiment_*.ipynb` the consent cell runs after the cell that opens the host.
     `type: singel_choice` with `parent=host`: `ValueError`, host visible `True`, `_allow_close` `False`; `host.close()` from a new cell closes it.
     The rule "every cell that can fail on the config runs before the welcome cell" does not cover the questionnaire configs.
     Fix direction: one package function that validates a questionnaire config (types, the indexed `ui:` keys), called in the setup cell before the host opens.
     Repro: `questionnaire_checks.py`, section 3.
   - ~~**A18. A participant id made of digits is counted as a fallback number, the id `9999` makes every later save without an id fail, and a second experiment named `abx_2` moves the numbers of `abx`.**~~ **DONE** (branch `night/results-fallback-number-pattern`, 2026-12-14) [reproduced; re-run for `save_results`; read only for `ResultsAutosaver` and for the notebook route]
    Fixed with a strict pattern and the smallest free number in place of the highest plus one, since a 4-digit id file has exactly the fallback shape.
     Where: `whispy/utils/results.py:71` (the pattern in `_next_number`), called from `_resolve_results_path` (`:115`).
     After a save with `participant_id="0412"` the next save without an id is `abx_0413_...` (expected `abx_0001_...`).
     After `participant_id="9999"`, `save_results(df, "abx", d)` raises `ValueError: fallback index for 'abx' exceeded 4 digits`; in a building block that comes at the save cell, after the run.
     `abx_2_0001_<timestamp>.csv` gives `abx_0003_...` for the first save of `abx`.
     Four one-digit `pid_*` answers give such an id.
     Fix direction: a stricter pattern (index, then exactly one timestamp `_\d{8}_\d{6}`, then an optional `_<n>`), or a marker for id files; existing file names must not change.
     Repro: `results_checks.py`, sections 1 and 2.
   - ~~**A19. A mistyped number in `staircase:`, `experiment:` or `test:` gives a bare Python error that names no key, or is cut down without a message.**~~ [reproduced; re-run]
     Dropped 2026-12-14 in the owner's review: the fix is a typed reader for every number key in three config blocks; every case already fails at load time, before a participant is seated, and the silent cases need a fraction or a quoted boolean in the YAML.
     Where: `whispy/staircase.py:126-153` (`int(...)` on every value), `:228` (`int(start_index)`), `whispy/screens.py:160` (`repetitions`), `:166` (`seed`), `:172` (`shuffle_trials`), `:315` (`n_choices`).
     Two hunters met it (`staircase`, `io`).
     `n_down:`, `max_trials:`, `start_index:` or `repetitions:` left empty: `TypeError: int() argument must be ... not 'NoneType'`; `max_trials: .inf`: `OverflowError`; `max_trials: many`, `repetitions: two`, `n_choices: three`: `ValueError: invalid literal for int()`; `test:` as a list: `AttributeError`; `seed: [1]`: `TypeError` from `random.py`.
     Accepted and changed: `n_down: 2.9` is 2, `max_trials: 20.7` is 20, `repetitions: 2.9` is 2, `n_choices: 2.9` is 2, `step: true` is 1, `shuffle_trials: "false"` shuffles.
     `reversals_for_threshold: 99` and `reversals_for_big_step: 99` are accepted with `max_reversals: 6`; with 8 in place of 4 the threshold moved in 934 of 1000 simulated runs, by 0.46 levels on average and 2.33 at most.
     Fix direction: one helper that reads a whole number (not `bool`, not a fraction) or a boolean from a config block and raises `ValueError` with the key name; refuse `reversals_for_threshold > max_reversals`; the shipped configs must give the same screens.
     Repro: `staircase_checks.py types`, `staircase_checks.py threshold`, and `io_checks.py`, sections C and D.
   - ~~**A20. A malformed `experiment:` block fails with a bare Python error that names no block, section or key, or is accepted without a message.**~~ [reproduced; re-run]
     Dropped 2026-12-14 in the owner's review: the fix is a validation layer over the whole `experiment:` block; every error case already stops at load time, and the silent cases (`test: []`, a negative `max_conditions_per_gui`) are deliberate misuse.
     Where: `whispy/experiment_scheduler.py:191-198` and `:229` (`_course`).
     Block without `block_name`: `IndexError`; section without `test`: `KeyError: 'test'`; `test: 5`: `TypeError`; an empty `- section:`: `TypeError`; `test: abc` shuffled: `AxisError`, fixed order: accepted as 3 conditions `a`, `b`, `c`; `test: []`: the section is dropped with no message.
     `max_conditions_per_gui=0`: `ZeroDivisionError`; `-1`: 0 screens for 8 conditions.
     All fail or pass at load time, so no participant is affected.
     Fix direction: validate the block once at the top of `_course` and raise one `ValueError` that names the block, the section and the key, as `abx_screens` does; `max_conditions_per_gui` must be an int of at least 1; valid configs must give the same schedule for the same seed.
     Repro: `scheduler_checks.py degenerate`.
   - ~~**A21. A key left empty in YAML (`port:`, `stop_args:`, `stimuli:`, `OSCHandler:`, `ip:`, `output:`) gives a raw Python error or a wrong target in place of the default.**~~ [reproduced; re-run]
     Dropped 2026-12-14 in the owner's review: the fix is `None` handling for every key of the `OSCHandler:` block; all but `ip:` stop at load time, and an empty key is a rare edit.
     Where: `whispy/interfaces/stimuli_handlers.py:197-204` (`.get(key, default)` returns `None` for a key that is present and empty), `whispy/interfaces/factory.py:60` and `whispy/utils/stimuli_checks.py:240` (`str(None)` becomes `'none'`).
     `port:` gives `TypeError`; `stop_args:` gives `TypeError`; `stimuli:` and an empty `OSCHandler:` give `AttributeError`; `ip:` builds a handler with the target host `'None'`; `output:` gives `Unknown output backend 'none'`; `port: abc` gives a bare `ValueError` while `check_stimuli` says ready.
     With `stimuli: {}` the handler builds with zero stimuli while `check_stimuli` reports a problem.
     Fix direction: `None` means the default (as in `load_design`), a wrong type raises a `ValueError` that names the key, and `OSCHandler` refuses an empty `stimuli:`.
     Repro: `audio_null_keys.py` and `audio_checks.py output_key`.
   - ~~**A22. A WAV with zero samples makes the pre-flight check crash with a NumPy error in place of a report.**~~ **DONE** (branch `night/stimuli-check-empty-wav`, 2026-12-14) [reproduced; re-run]
     Closed: `_load_audio_stimuli` reports "id 's': empty.wav has no samples" and goes on with the next file; the report line says `EMPTY`; `check_stimuli` returns `False` and `SoundDevice` lists it in its one `ValueError`. Tests in `tests/test_stimuli_checks.py`.
     Where: `whispy/utils/stimuli_checks.py:94` (`np.max(np.abs(signal.time))`, outside the `try` at `:85-87`).
     `check_stimuli(cfg, dir)` with `strict=False`, documented to return a bool, raises `ValueError: zero-size array to reduction operation maximum which has no identity`; `SoundDevice` raises the same text, which names neither the id nor the file.
     It stops at load time.
     Fix direction: report "id 's': empty.wav has no samples" as one problem line and go on with the next file.
     Repro: `audio_checks.py empty`.
   - ~~**A23. A WAV cut off during copy passes the pre-flight check and plays as a shorter stimulus.**~~ **DONE** (branch `night/stimuli-check-truncated-wav`, 2026-12-14) [reproduced; re-run]
     Closed: `soundfile.info().frames` follows the frames present, not the header, so `_wav_header_frames` reads the RIFF `data` chunk size; a shorter file is reported as "id 's': trunc.wav is cut off: it holds 22050 of the 44100 samples its header declares (0.500 s of 1.000 s)", the report line says `<-- CUT OFF` and every line shows the duration; `check_stimuli` returns `False` and `SoundDevice` lists it in its one `ValueError`. Tests in `tests/test_stimuli_checks.py`.
     Where: `whispy/utils/stimuli_checks.py:86` (`pf.io.read_audio`; the header's frame count is never compared with what was read).
     A 1 s PCM_16 file cut to 50 % of its data loads as 22050 of 44100 samples, cut to 1 % as 441; `check_stimuli` returns `True` both times and the report line shows only rate and peak.
     A file cut inside the header is refused correctly.
     Fix direction: compare the frames read with `soundfile.info(path).frames` and report a mismatch; a duration in the report line would also show it.
     Repro: `audio_checks.py empty`.
   - ~~**A24. A config with the same key twice loses the first block without a message.**~~ **DONE** (branch `night/yaml-duplicate-keys`, 2026-12-14) [reproduced; re-run]
     Where: `whispy/utils/config.py:37` (`yaml.safe_load` in `read_config`).
     `ui:\n  a: 1\nui:\n  b: 2` loads as `{'ui': {'b': 2}}`, and the newer UIs then use their defaults for the lost keys.
     Fix direction: a `SafeLoader` subclass whose mapping constructor raises on a duplicate key, with the key and the line.
     Repro: `io_checks.py`, section F.
   - ~~**A25. The MUSHRA RT plots count one screen's reaction time one time per test stimulus.**~~ **DONE** (branch `night/mushra-rt-plots-per-screen`, 2026-12-14)
     `plot_mushra_rt_over_trials` and `plot_mushra_rt_boxplot` keep one row per (`block`, `section`, `trial_id`); the repro now gives 3 points 10, 15, 25 and a median of 25.0, checked by two tests in `tests/test_plotting.py`.
   - ~~**A26. A results CSV does not give back the stimulus ids: text ids that look like numbers change, different ids merge in the plots, and numeric ids sort as text.**~~ **DONE** (branch `results-ids`, 2026-12-23) [reproduced; re-run]
     `_load` reads the ids as text and `_sorted_ids` orders them; the format of the files did not change.
     Where: `whispy/utils/plotting.py:37` and `whispy/utils/summaries.py:50` (`pd.read_csv` with no `dtype`), `summaries.py:139` (`astype(str)` before the sort).
     Two hunters met it (`results` pass 2, `io`).
     In memory `test` is `['01', '02', '1.0', '1e3']`; after `save_results` and `read_results` it is `[1.0, 2.0, 1.0, 1000.0]`, and `plot_mushra_mean_ratings` shows 3 stimuli in place of 4, with `01` and `1.0` as one point.
     `scale_test_summary` orders the ids 1, 2, 10 as `['1', '10', '2']`, and the mean ratings plot orders `ref / 01, ref / 10, ref / 2`; the docstring says "sorted by name", so the values are correct and only the order surprises.
     Fix direction: read the id columns (`test`, `reference`, `stimulus`, `a`, `b`, `x`, `correct`, `selected`) as text in the one CSV loader, and sort numerically when every id is a number; `rating` and `rt` stay numeric.
     Repro: `results_mushra_plots.py`, sections 4 and 5, and `io_checks.py`, section B.
   - ~~**A27. The results file of an autosaver is a zero-byte file until the first trial, and the summaries and plots fail on it with a pandas error.**~~ **DONE** (branch `night/empty-results-file-error`, 2026-12-14) [reproduced; re-run]
     Closed: `summaries._load`, which `Plotting.read_results` now also uses, raises `ValueError: the results file <path> is empty: the run stopped before the first trial`; the reservation by `touch` is unchanged.
     Where: `whispy/utils/results.py:162` (`touch`) and `:166` (early return for an empty table); `whispy/utils/summaries.py:50` and `whispy/utils/plotting.py:37`.
     `abx_summary(path)` and `plot_abx_rt_boxplot(path)` raise `EmptyDataError: No columns to parse from file`.
     Read only: each aborted start also takes one fallback number.
     Fix direction: a clear error in the one loader ("the results file is empty: the run stopped before the first trial"), or a reservation that does not use the final name; the reservation against a second autosaver must stay.
     Repro: `results_checks.py`, section 4.
   - ~~**A28. `Plotting.save_plot` overwrites a plot saved with the same name in the same second.**~~ **DONE** (branch `night/save-plot-unique-name`, 2026-12-14) [reproduced; re-run]
     Where: `whispy/utils/plotting.py:96` (`save_plot`, a timestamp with seconds and no uniqueness check).
     Three different figures saved with `name="staircase"`: 1 file on disk, 1 path returned 3 times.
     Fix direction: the `_2`, `_3` rule of `save_results` (`_unique_path`); the first file keeps the name `<name>_<timestamp>.png`.
     Repro: `results_checks.py`, section 3.
   - ~~**A29. YAML `Yes`/`No` options are shown and stored in lower case, and `required: 'false'` is required.**~~ [reproduced; re-run; low]
     Dropped 2026-12-14 in the owner's review: YAML reads `Yes` as a boolean by its own rules, and a quoted option avoids it; code that undoes YAML's typing would surprise more than it helps.
     Where: `whispy/ui/questionnaire.py:711` (`_as_option_text`) and the `bool(question_cfg.get("required"))` of the base question widget.
     `options: [Yes, No, Maybe]` is shown as `['yes', 'no', 'Maybe']`.
     `docs/USER_MANUAL.md` does not tell the researcher to quote such options.
     Fix direction: show booleans as `Yes`/`No` or document the quoting; parse `required` strictly.
     Repro: `questionnaire_checks.py`, section 6.

   **Group B: needs the API, an unusual input or a second handler.**

   - ~~**B1. ABX results whose `correct_bool` is text, or is missing, are reported as 100 % correct.**~~ **DONE** (branch `night/abx-correct-bool-parsing`, 2026-12-14) [reproduced; re-run]
     Closed: `_parse_bool` in `whispy/utils/summaries.py` maps the column through a fixed table (real booleans, `True/False` in any case, `1/0`, empty as incorrect) and raises a `ValueError` naming any other value, so `WAHR/FALSCH`, `yes/no` and `TRUE, FALSE, FALSE, no` are refused; `_correctness` scores results without `correct_bool` as `selected == correct` (ABX, N-AFC) or reads a staircase's boolean `correct`. `abx_summary` and every ABX and staircase plot use them. Section A and sections 6 and 7 now give 25.0 %, a `ValueError` or bar height 0.0.
     Where: `whispy/utils/summaries.py:91` (`fillna(False).astype(bool)`), `whispy/utils/plotting.py:52` (ABX fallback from `correct`) and `:45` (same fallback for the staircase kind, read only for N-AFC rows).
     Two hunters met it (`results`, `io`).
     A CSV with 1 correct trial of 4: `True/False`, `true/false` and `1/0` give 25.0 %; `WAHR/FALSCH` (a German spreadsheet) and `yes/no` give 100.0 %; cells `TRUE, FALSE, FALSE, no` give 4 of 4.
     ABX rows with `correct` and no `correct_bool`, all 4 answered wrong: bar height 1.0.
     Fix direction: map the column through an explicit table of accepted values and raise `ValueError` for any other; for ABX and N-AFC derive a missing column as `selected == correct` or raise; real boolean columns and missing values must give the same result as now.
     Repro: `io_checks.py`, section A, and `results_checks.py`, sections 6 and 7.
   - ~~**B2. With a looping `SoundDevice` the N-AFC autoplay has no silence between the intervals.**~~ [reproduced; re-run]
     Dropped 2026-12-14 in the owner's review: the fix adds a second timer step to the autoplay run-through for a combination (`loop=True` with N-AFC autoplay) that no shipped notebook uses.
     Where: `whispy/ui/n_afc.py:528` (`_on_autoplay_timeout`: the next timeout is `duration + autoplay_gap` and nothing stops the playback when the stimulus ends), `:502` (a looping handler is stopped only after the last interval).
     3 intervals of 0.5 s, `autoplay_gap: 0.3`: with `loop=False` each timeout gives `stop`, `play(loop=False)`; with `loop=True` each gives `stop`, `play(loop=True)` and the next after 800 ms with no `stop` between, so the stimulus sounds for 800 ms.
     The shipped N-AFC notebooks use `loop=False`; a notebook built from the MUSHRA one (`loop=True`) with `test.autoplay: true` meets it.
     Fix direction: stop the handler when the stimulus ends during the run-through, or play the run-through without the loop; manual clicks and the `loop=False` timing must not move.
     Repro: `audio_autoplay_loop.py`.
   - ~~**B3. A failing `stop()` or `play()` on a MUSHRA tile raises inside a Qt slot: in a kernel every tile switch prints a traceback, and in plain Python the process aborts.**~~ **DONE** (branch `night/mushra-tile-playback-guard`, 2026-12-14) [reproduced; re-run with an `excepthook`; the abort in plain Python was run by the hunter only]
     Where: `whispy/ui/drag_and_drop_mushra.py:258` (`_on_tile_deactivated`, `stop` with no guard) and `:252` (`_on_tile_activated`, `play` with no guard; A7 shows its `KeyError`).
     With a stub whose `stop` raises: 3 tiles and Continue give 3 tracebacks to the hook, and the trial is still released.
     `tests/test_playback_stop.py::test_raising_stop_never_blocks_trial_end` does not cover this path.
     Fix direction: route both calls through the swallow-errors helper of the trial end, with the `str(id)` retry the other UIs have; a working handler must still get `stop(stimulus_name)`.
     Repro: `ui_trials_checks.py mushrastop-hook`; `ui_trials_checks.py mushrastop` aborts the process on purpose.
   - ~~**B4. A second `SoundDevice` with another sampling rate changes the playback speed of the first one.**~~ **DONE** (branch `night/sounddevice-own-samplerate`, 2026-12-14) [reproduced; re-run]
     Each handler now passes its own rate to `sd.play` and no longer writes `sd.default.samplerate`; `audio_checks.py rates` gives speed x1.0000; test `test_each_sounddevice_plays_at_its_own_sampling_rate`.
     Where: `whispy/interfaces/stimuli_handlers.py:100` (`sd.default.samplerate`, a process-wide setting) and `:113` (`sd.play(...)` with no `samplerate=`).
     Handler 1 at 44100 Hz, handler 2 at 48000 Hz: `h1.play('x')` then plays at 48000 Hz, speed x1.0884, 0.9187 s in place of 1.0000 s.
     Needs two tests in one kernel with different rates.
     Fix direction: pass `samplerate=self.sampling_rate` to `sd.play` and stop writing the global default.
     Repro: `audio_checks.py rates`.
   - ~~**B5. `threshold()` returns the mean reversal index, not the mean level, when the levels are NumPy integers or `float32`.**~~ **DONE** (branch `night/staircase-threshold-numpy-levels`, 2026-12-14) [reproduced; re-run]
     Where: `whispy/staircase.py:432` (`isinstance(v, (int, float))`).
     Reversal levels 19, 20, 19, 20, 19, 20: a list of `int` and `np.float64` give 19.5; `np.arange(10, 21)` and `np.float32` give 9.5.
     Not through YAML, which gives plain numbers.
     Fix direction: test with `numbers.Real`, exclude `bool` and `np.bool_`, return a plain `float`.
     Repro: `staircase_checks.py numpy`.
   - ~~**B6. The documented `build_screen=None` loop cannot record a trial.**~~ **DONE** (branch `night/staircase-timer-without-build-screen`, 2026-12-14) [reproduced; re-run]
     The timer now starts in `__init__` and after each `update()`; `staircase_checks.py none` records the trial.
     Where: `whispy/staircase.py:281` (`next_screen` sets the timer, then raises `ValueError` without a `build_screen`), `:312` (`update` reads `_start_time`, which `__init__` never sets).
     `Staircase([1, 2, 3, 4]).update(True)` gives `AttributeError: 'Staircase' object has no attribute '_start_time'`; 0 trials recorded.
     Fix direction: start the timer in `__init__` and again at the end of each `update()`; `next_screen()` keeps restarting it.
     Repro: `staircase_checks.py none`.
   - ~~**B7. A `run_trial` that returns nothing is recorded as a wrong answer on every trial, and one that returns a non-empty string as correct.**~~ [reproduced; re-run]
     Dropped 2026-12-14 in the owner's review: a `run_trial` hook that returns no bool is a programming error in custom code; strict type checks on every hook result add noise for no user.
     Where: `whispy/staircase.py:314` (`correct = bool(correct)`).
     Returning `None`: 20 trials, 20 recorded as wrong; returning the string `'False'`: 20 of 20 recorded as correct.
     The other three run functions check the hook's return type.
     Fix direction: `update()` raises `TypeError` unless the value is a `bool` or `numpy.bool_`.
     Repro: `staircase_checks.py returns`.
   - ~~**B8. `participant_id_from_consent` builds an id from a blank field after a CSV round trip, and from float text for numeric fields.**~~ **DONE** (branch `night/consent-id-after-csv`, 2026-12-14) [reproduced; re-run]
     Fixed: NaN counts as blank and an integral float is written as an integer; section 4 now gives `7777` and `None`.
     Where: `whispy/utils/results.py:36` (`participant_id_from_consent`).
     Blank `pid_4` and three fields `A`: `None` in memory, `AAAnan` after `to_csv` and `read_csv`.
     Four numeric fields, each typed `7`: `7.07.07.07.0`.
     The shipped notebooks call it on the in-memory frame with text fields.
     Fix direction: treat NaN as blank and format an integral float without `.0`.
     Repro: `questionnaire_checks.py`, section 4.
   - ~~**B9. `plot_abx_accuracy_by_section` fails on results without `section_name`, where `abx_summary` gives the `overall` row.**~~ [reproduced; re-run]
     Dropped 2026-12-14 in the owner's review: only hand-built ABX rows lack `section_name`; the notebooks always write it.
     Where: `whispy/utils/plotting.py:388-392`.
     The summary returns n=2, 50.0 %, CI 9.5 to 90.5; the plot raises `KeyError: 'section_name'`.
     Fix direction: draw one `overall` bar, or raise the `ValueError` used for `correct_bool`.
     Repro: `results_checks.py`, section 5.
   - ~~**B10. `plot_mushra_summary_distribution` with `ax=` draws only the first attribute and drops the others without a message.**~~ **DONE** (branch `night/mushra-distribution-ax-attributes`, 2026-12-14): `ax=` with more than one attribute now raises a `ValueError` that names them.
     Where: `whispy/utils/plotting.py:701` (`axes = [ax]`) and the `zip(axes, attribute_groups)` loop below it.
     2 attributes (`quality`, `width`): one subplot, title `... (Attribute: quality)`.
     Fix direction: refuse `ax=` with more than one attribute, or accept a sequence of axes.
     Repro: `results_mushra_plots.py`, section 1.
   - ~~**B11. `SoundDevice(cfg_dict, ...)` writes the loaded signals into the caller's config dict.**~~ [reproduced; re-run]
     Dropped 2026-12-14 in the owner's review: the fix splits the signals out of the stimulus mapping that `NAFC._stimulus_duration` reads; the shipped notebooks pass a path, not a dict, so nobody meets it.
     Where: `whispy/interfaces/stimuli_handlers.py:96`.
     After the call each entry has the keys `['file', 'signal']`, and `yaml.safe_dump(cfg)` raises `RepresenterError`.
     The shipped notebooks pass the path, not the dict.
     Fix direction: keep the signals in the handler's own mapping; `NAFC._stimulus_duration` appears to read the loaded signal from the handler (not checked), so that access must keep working.
     Repro: `audio_checks.py mutate`.
   - ~~**B12. A system clock that is set back during a trial gives a negative `rt`.**~~ [reproduced; re-run with a simulated clock]
     Dropped 2026-12-14 in the owner's review: a clock that is set back in the middle of a trial is too rare to justify a monotonic-clock change in four UIs.
     Where: `whispy/staircase.py:281` and `:312`, `whispy/ui/n_afc.py:182`, `abx.py:155`, `scale_testing.py:227` (`time.time()`).
     With the clock one hour behind before `update()`: `rt` -3600.0 s.
     Fix direction: `time.monotonic()` for every `rt` in the package.
     Repro: `staircase_checks.py clock`.
   - ~~**B13. The N-AFC autoplay gives every stimulus of a handler that is not a `SoundDevice` 1 s, so longer OSC stimuli overlap.**~~ [read only]
     Dropped 2026-12-14 in the owner's review: this is a missing feature (a per-stimulus duration for OSC), not a defect; the 1 s fallback is in the docstring.
     Where: `whispy/ui/n_afc.py:482-494` (`_stimulus_duration` returns `1.0`).
     A 3 s OSC stimulus gets its next `play` message after `1.0 + autoplay_gap` seconds.
     No config key gives the duration, and `docs/USER_MANUAL.md` does not name the 1 s fallback.
     Fix direction: an optional `duration` per stimulus under `OSCHandler.stimuli`, read by `_stimulus_duration`, with the 1 s default.
     Repro: none.
   - ~~**B14. An ABX screen whose `x` is neither `a` nor `b` is scored with `correct = "B"` and no warning.**~~ [read only]
     Dropped 2026-12-14 in the owner's review: only a hand-built screen can have an `x` outside its pair; `abx_screens` always draws `x` from the pair.
     Where: `whispy/ui/abx.py:246` (`correct = "A" if x == a else "B"`).
     `abx_screens` always draws `x` from the pair, so only a hand-built screen meets it.
     Fix direction: fall back to a drawn `x`, or raise when the screen is built.
     Repro: none.

   **Group C: the tests, where the harm is a wrong verdict.**
   Each entry is a deliberate one-line break of `whispy/` that all 548 tests pass.

   - ~~**C1. No test covers `Questionnaire`: the required-answer gate, `depends_on` and the `None` answer of a hidden question can all break.**~~ **DONE** (branch `night/questionnaire-gate-tests`, 2026-12-14)
     Closed: `tests/test_questionnaire_gate.py` drives an inline questionnaire headless (gate with hint, hidden required dependent, dependent on a `single_choice` option, answered-then-hidden answer is missing); `tests_mutate.py 0 1 2 12 13` are now all killed.
     Where: `whispy/ui/questionnaire.py:302-306` (`get_missing_required_labels`), `:371` (`is_active`), `:172` (`get_results`); `tests/` names `Questionnaire` only in `test_experiment_host.py`.
     5 breaks pass: the gate off; `is_active()` dropped from the gate; `is_active()` always `True`; a hidden question keeps its answer; the `depends_on` values ignored.
     Fix direction: a `tests/test_questionnaire.py` with an inline questionnaire, driven headless, that asserts the gate, the hidden-and-required case and the result rows.
     Repro: `tests_mutate.py 0 1 2 12 13`.
   - ~~**C2. Three gates can lose one half and the suite passes: ABX without X played, ScaleTest without the stimulus played, MUSHRA without every tile activated.**~~ **DONE** (branch `night/gate-half-tests`, 2026-12-14: `tests/test_gate_parts.py` kills `tests_mutate.py 3 4 7 8 9`)
     Where: `whispy/ui/abx.py:568` (`_all_played`), `whispy/ui/scale_testing.py:868-870` (`_all_complete`), `whispy/ui/drag_and_drop_mushra.py:326` (`_on_continue_clicked`).
     Breaks 4, 7 and 9 pass; the ABX gate fully off (3) is caught.
     Fix direction: one test per missing part (play two of three, submit, assert the trial is still open), for each of the three UIs.
     Repro: `tests_mutate.py 4 7 9`.
   - ~~**C3. N-AFC can stop shuffling its buttons, and the suite passes.**~~ **DONE** (branch `night/nafc-shuffle-test`, 2026-12-14: `tests/test_nafc_shuffle.py` kills `tests_mutate.py 28`)
     Where: `whispy/ui/n_afc.py:258` (`random.shuffle(choices)`).
     Without the shuffle the correct interval is always at the same position, for every staircase participant.
     Fix direction: a test that builds the same screen many times and asserts that the correct id appears at more than one position, and that `choices` in the results is the shown order.
     Repro: `tests_mutate.py 28`.
   - ~~**C4. `run_staircase` can leave the window open after a kernel interrupt, and the suite passes.**~~ **DONE** (branch `night/staircase-interrupt-test`, 2026-12-14) [reproduced; re-run]
     Closed by `test_staircase_error_closes_the_window_and_keeps_the_history`, now over `RuntimeError` and `KeyboardInterrupt`, with and without `parent`; `tests_mutate.py 18` is killed.
     Where: `whispy/runners.py:418` (`except BaseException` changed to `except Exception`); the same change in `_run_screens` (`:126`) is caught.
     Fix direction: the `KeyboardInterrupt` test of `tests/test_runners.py` parametrized over `run_staircase`, with and without `parent`.
     Repro: `tests_mutate.py 18`.
   - ~~**C5. The suite cannot fail on the close guard, the monitor selection, the blocking loop or the popup life cycle: 11 of 12 breaks of the shell pass.**~~ **DONE** (branches `night/window-shell-guard-tests` and `night/screen-selection-tests`, 2026-12-14; both merged 2026-12-16)
     First piece DONE (branch `night/window-shell-guard-tests`, 2026-12-14): `tests/test_window_shell.py` tests the close guard, the host close button, the real `wait_until_closed()` released by a timer, the release of a waiting trial on close, and the popup life cycle; `ui_shell_mutate.py` M1, M3, M6, M8, M9, M10 and M11 now fail. Open: the monitor selection (M2, M4, M5, M7).
     Where: `tests/test_experiment_host.py:141` (`test_resolve_screen_is_failsafe` asserts only the fallback), `tests/test_runners.py` (replaces `wait_until_closed`, so the real loop never runs); no test uses `_allow_close` as a guard, `closeEvent`, `_orphaned_windows` or a second screen.
     Passing breaks: close guard removed; a visible host no longer keeps its screen; `closeEvent` does not quit the child loop; `screen: <index>` and `screen: <name>` return primary; window not moved to the target screen; host close button not disabled; `unblock()` does nothing; `wait_until_closed()` never blocks; popup not kept in `_orphaned_windows`; popup Continue does not close the popup.
     Fix direction: headless tests with two simulated screens (`QT_QPA_PLATFORM=offscreen:configfile=...`, as `ui_shell_checks.py` does), a test of the real `wait_until_closed` released by a timer, and tests of the guard and the popup.
     Repro: `ui_shell_mutate.py` (about 1 minute).
   - ~~**C6. `SoundDevice.play` and `stop` have no test: four breaks of them pass.**~~ **DONE** (branch `night/sounddevice-play-stop-tests`, 2026-12-14)
     Closed: `tests/test_sounddevice_playback.py` records `sounddevice.play` and `stop` and asserts the array shape, the `loop` flag and the stops; `audio_mutants.sh` M1, M2 and M4 now fail. The sampling-rate break (M3) is left to B4, whose fix passes `samplerate=` to `sd.play` and tests it.
     Where: `tests/test_stimuli_handlers.py:80` (`test_loop_reaches_the_sounddevice` asserts only the attribute `handler.loop`); code under test `whispy/interfaces/stimuli_handlers.py:100`, `:112`, `:113`, `:128`.
     Passing breaks: `play` ignores `loop`; `play` and `stop` never call `sd.stop()`; `sd.default.samplerate` never set; `play` passes `time` in place of `time.T`.
     Backlog item 4 was closed for handler loading, which holds.
     Fix direction: tests that replace `sounddevice.play` and `stop` with recorders and assert the array shape, the `loop` flag, the sampling rate and the stops.
     Repro: `audio_mutants.sh`.
   - ~~**C7. The suite does not check the staircase `rt`, 4 of the 6 constructor validations, or the default simulated listener.**~~ **DONE** (`tests/test_staircase_validation.py`, `tests/test_staircase_rt.py`) [reproduced; re-run]
     Checked 2026-12-23 with 11 breaks of `whispy/staircase.py` (`rt`, all 8 validations, the default listener): the suite finds all of them.
     Where: `tests/test_staircase.py`, `tests/test_runners.py`.
     8 of 26 breaks of `whispy/staircase.py` pass: `rt` always 0; the `rt` timer started once only; the default listener of `simulate_staircase` at 0.98 for every level; no validation of `step`, of `big_step`, of `max_reversals` and `max_trials`, of `reversals_for_threshold`; empty `levels` accepted.
     The step, reversal, stop, clamp, threshold and progress breaks are all caught, so backlog item 1 holds.
     Fix direction: a test that fakes `time.time` and asserts `rt` per trial; one parametrized test over the invalid constructor values; a value test of the default `p_correct`.
     Repro: `staircase_mutate.py` (about 2 minutes).
     The `rt` part is DONE (branch `staircase-autoplay-rt`, 2026-12-23): `tests/test_staircase_rt.py` and `tests/test_staircase.py` fail for "`rt` always 0" and for "timer started once only".
   - ~~**C8. No test notices when the conditions of a 2-condition section are no longer shuffled, or when an unseeded schedule is the same on every run.**~~ **DONE** (branch `night/scheduler-two-condition-shuffle-test`, 2026-12-14: two tests in `tests/test_experiment_scheduler.py` catch both edits)
     Where: `tests/test_experiment_scheduler.py:163` (`test_each_level_is_really_randomized` uses a 3-condition section only); code under test `whispy/experiment_scheduler.py:194` and `:157`.
     `n_conditions > 1` changed to `> 2`: 548 passed, and every section of the shipped MUSHRA config has exactly 2 conditions.
     `random_seed = int(time.time())` changed to `random_seed = 0`: 548 passed.
     Fix direction: a test that a 2-condition section comes out in both orders over some seeds, and a test that two unseeded schedules with `time.time` patched to two values differ.
     Repro: apply either edit in a clean worktree, then `conda run -n whispy python -m pytest -q`.
   - ~~**C9. Three documented defaults can change and the suite passes: the ABX shuffle, the ABX seed, and the 3 intervals of `staircase_screen`.**~~ **DONE** (branch `night/screen-defaults-tests`, 2026-12-14: `tests/test_screen_defaults.py` kills `tests_mutate.py 21 22` and `tests_mutate_2.py 11`)
     Where: `whispy/screens.py:172` (`shuffle_trials` default), `:166` (`seed` default), `:315` (`n_choices` default 3 changed to 2, which moves the chance level from 1/3 to 1/2).
     Fix direction: tests with configs that leave the keys out.
     Repro: `tests_mutate.py 21 22` and `tests_mutate_2.py 11`.
   - ~~**C10. Two result columns can hold a wrong value and the suite passes: the MUSHRA `rt` and the ScaleTest `scale_max`.**~~ **DONE** (branch `night/result-column-tests`, 2026-12-14) [reproduced; re-run]
     Closed: `tests/test_result_columns.py` drives one ScaleTest screen (three questions that differ in every recorded field, each with a minimum unlike its maximum) and one MUSHRA screen (tiles dropped at known values, no `debug`) through their gates and asserts every column `CLAUDE.md` lists, value by value; `tests_mutate.py 10` and `tests_mutate_2.py 3` are now killed.
     Where: `whispy/ui/drag_and_drop_mushra.py:379` (`row["rt"]` set to `None`), `whispy/ui/scale_testing.py:1019` (`scale_max` given `spec.minimum`).
     Not checked: `scale_min`, `scale_type`, `interaction_method`, `prompt`.
     Fix direction: the result tests assert every column that `CLAUDE.md` lists, with a question whose minimum and maximum differ.
     Repro: `tests_mutate.py 10` and `tests_mutate_2.py 3`.
   - ~~**C11. The ABX accuracy plot can draw any interval, and the suite passes.**~~ **DONE** (branch `night/abx-plot-interval-test`, 2026-12-14): `tests/test_abx_plot_interval.py`; `tests_mutate.py 27` is now KILLED. [reproduced; re-run]
     Where: `whispy/utils/plotting.py:398` (`wilson_interval(p, n, ci)` replaced by `0.0, 1.0`).
     Fix direction: with `ax=`, read the error bar ends from the axes and compare them with `abx_summary` for the same data.
     Repro: `tests_mutate.py 27`.
   - ~~**C12. The conversion of the MUSHRA `reference` to a plain value has no test that can fail.**~~ [reproduced; re-run]
     Dropped 2026-12-14 in the owner's review: the conversion guards against a value the scheduler does not produce today; a test for it would need a patched scheduler.
     Where: `whispy/screens.py:96` (`screen['reference'] = _plain(scheduled['reference'])`); `tests/test_screens.py:319` asserts the type and passes without the line.
     Fix direction: a test that gives `mushra_screens` a NumPy scalar reference and asserts a plain value.
     Repro: `tests_mutate_2.py 7`.
   - ~~**C13. `tests/test_notebooks.py` only refuses the word `host` above the welcome cell, so a window opened there another way passes.**~~ [read only] **DONE** (branch `night/notebook-window-check`, 2026-12-14)
     The cells above the welcome cell may not call a class of `whispy.ui.__all__`, a function of `whispy.runners.__all__` or `.run(`; a parametrized test inserts such a call into an in-memory copy of each full experiment.
     Where: `tests/test_notebooks.py:68` (`assert "host" not in cell`).
     A cell with `InfoWindow("Please wait")` above the welcome cell has no `host` and is none of the four checked calls.
     Fix direction: also refuse the window classes and the run functions (`InfoWindow(`, `Questionnaire(`, `ExperimentHost(`, `run_`) in those cells.
     Repro: none.

   One fix per branch.
   Strike an entry through here when it closes, with the branch and the date.
   A fix takes its test into the project's suite; the repro programs stay where they are.

13. **Found outside their tasks during the overnight run 2026-12-14 and its review: 19 entries in 3 groups.**
   Source: the task files of `.claude/overnight/2026-12-14-1644/` (section "Noticed outside the tasks" of its `report.html`), the human checks of 2026-12-15, and the merge of the 40 branches.
   The task number in brackets is the worker that found it; its task file has the details.
   Grades: *measured* means that a worker or a check ran it and gave the number; *read only* means that it comes from reading the code and nobody ran it.
   Line numbers are those of `b31ea5c`, or of the base `6b46e3c` where the entry says so.

   **Group A: a participant or a researcher can meet it.**

   - ~~**A1. A MUSHRA tile that is clicked but not moved stays in the staging column and is saved as the scale minimum, the same value as a real minimum rating.**~~ **DONE** (branch `mushra-unplaced-tile`, 2026-12-16) [read only] (26)
     The owner chose to refuse Continue. The entry was half right: a release clamps a tile onto the scale, so a click moves a staged tile onto the minimum line rather than leaving it in the staging column, and the saved value is the minimum either way. The gate therefore counts what the participant did, not where the tile is: `DragAndDropMUSHRA` refuses Continue with "You have to drag each sound onto the scale." until every test tile has been dragged (a release after a move) or double-clicked to the neutral value; the listen hint still comes first, the reference is never required, and `debug=True` skips it. `tests/test_gate_parts.py` holds the click-to-minimum behaviour and the gate; the new tests fail on the old code. Needs a person: one MUSHRA screen run by hand, to feel that a participant who means the minimum can still give it (drag the tile a little, it stays on the minimum line).
   - ~~**A2. After an ignored close request a popup stays visible but is no longer in `_orphaned_windows`, so Python can collect it and it disappears.**~~ **DECLINED** by the owner, 2026-12-23 [measured] (32)
     The hint of a test screen is held by the screen itself since `one-popup-per-screen`; only an info window opened by own code and not stored is left.
     Where: `InfoWindow.closeEvent` in `whispy/ui/info_window.py` removes the popup from the registry before the base `closeEvent` reads `_allow_close`.
     Fix direction: remove it only when the close is accepted.
   - ~~**A3. With a closed host, `Questionnaire` and the welcome and thank-you `InfoWindow`s return at once, and a questionnaire then gives rows with no answers.**~~ **DECLINED** by the owner, 2026-12-23 [read only] (35)
     Only possible when cells are run by hand after the window was closed; no answer is lost.
     Where: `whispy/ui/questionnaire.py:118` (base `6b46e3c`); task 35 checks `released` only in the four run functions.
     Fix direction: the same `released` check for a questionnaire and an info screen shown with `parent=host`.
   - ~~**A4. `plot_staircase` marks every trial as a reversal when the `reversal` column holds text such as `FALSCH`.**~~ **DECLINED** by the owner, 2026-12-23 [read only] (3)
     Only after saving the CSV over itself in a German Excel, which the manual warns about, and the wrong markers are easy to see.
     Where: `plot_df["reversal"].fillna(False).astype(bool)` in `whispy/utils/plotting.py`.
     Fix direction: map it through `_parse_bool`, as task 3 did for `correct_bool`.
   - ~~**A5. `Staircase.from_config` accepts `levels: [1, ~, 3]`: only `levels[0]` is checked, so a `None` level reaches a trial as a silent target.**~~ **DONE** (branch `check-before-first-screen`, 2026-12-23) [read only] (13)
     `Staircase.from_config` refuses every empty level and names its place in the list.
     `check_stimuli` now reports it, but the builder does not.
   - ~~**A6. `abx_screens` accepts `trial.task: ~` and shows an empty prompt.**~~ **DONE** (branch `check-before-first-screen`, 2026-12-23) [measured] (13)
     The screen builders of ABX, scale testing and staircase refuse a missing or empty `trial.task`.
   - ~~**A7. In `configs/scale_testing.yml` (lines 50-68 at `6b46e3c`) the comment describes per-stimulus questions as a mapping under `questions:` with a `_default` key, but the code reads a separate `per_stimulus_questions:` mapping with no `_default`.**~~ **DONE** (branch `check-before-first-screen`, 2026-12-23) [measured 2026-12-23: every screen shows the one fallback question] (4)
     The comment describes `per_stimulus_questions:` with `questions:` as the fallback, and a mapping under `questions:` is refused with the name of the right key.
     A researcher who follows the comment gets the fallback "Rate the stimulus" scale with no message.
   - ~~**A8. `values: [-1, -.5, 0, .5, 1]` in `configs/drag_and_drop_mushra.yml` (line 103 at `6b46e3c`) is read by PyYAML with the string `'-.5'`.**~~ **DONE** (branch `notebook-texts`, 2026-12-23) [measured] (26)
     All scale values of the file have a leading zero, and a test checks that they are numbers.
     The UI converts them with `float()`, so the ratings are correct, but code that reads the config values directly gets text. Fix: write `-0.5` and `0.5`.
   - ~~**A9. `DragAndDropMUSHRA` does not set `self._rt` in `__init__`, so `get_results()` before Continue raises `AttributeError`.**~~ **DONE** (branch `window-fixes`, 2026-12-23) [measured] (25, and check 36: closing a MUSHRA window prints it)
     `rt` is empty before Continue.
     `ABX` and `ScaleTest` set it to `None`.
   - ~~**A10. `error.partial_results` is missing, not empty, when no screen was completed.**~~ **DECLINED** by the owner, 2026-12-23 [measured] (check 35)
     Nothing can be saved in this case, and the manual says so.
     Where: `_attach_partial_results` in `whispy/runners.py` returns early for no rows, so `error.partial_results` raises `AttributeError` after a window closed on the first screen.
     Fix direction: always attach it (an empty DataFrame), as `CLAUDE.md` describes.
   - ~~**A11. The task prompts of N-AFC, ABX, ScaleTest, MUSHRA and the questionnaire still space a wrapped line closer than a hand-broken one (19 against 28 px at 14 pt).**~~ **DECLINED** by the owner, 2026-12-23 [measured on `InfoWindow`] (37)
     Appearance only; not worth a change of five UIs.
     Task 37 fixed it for `InfoWindow` with `_markdown_document()` in `whispy/ui/base.py`; the other UIs set their fonts later (some scale with the window height), so they need the helper applied after the font is known.
   - ~~**A12. On an info screen the Continue button ends about 90 px to the right of the text column, because the box includes the right margin of the quote block.**~~ **DECLINED** by the owner, 2026-12-23 [measured on a 3600 x 2260 screenshot] (check 37)
     Appearance only.
   - ~~**A13. A word wider than the available width (a long URL) is not broken and is cut off at the label edge of an info screen.**~~ **DECLINED** by the owner, 2026-12-23 [read only] (37)
     A short link avoids it.
   - ~~**A14. `content_area_size: "75"` reads as 7 % x 5 %, and `window_size: [-5, -5]` resolves to (-5, -5) for N-AFC, ABX and ScaleTest.**~~ **DONE** (branch `check-before-first-screen`, 2026-12-23) [measured] (9)
     `check_experiment` refuses both values in the setup cell.
     Fix direction: refuse a string and a non-positive size with the same fallback task 9 added for other bad values.

   **Group B: a developer or a test meets it.**

   - ~~**B1. `tests/test_screen_selection.py` fails when the machine is busy: its 20 s watchdog (`QTimer.singleShot(20000, lambda: os._exit(3))`) ended the subprocess once while Qt font loading took 24 s.**~~ **DONE** (branch `test-time-limit`, 2026-12-23) [measured, once, during the merge] (merge)
     120 s in all three test files that have such a watchdog.
     A second run of the same commit passed in 30.9 s. Fix direction: a longer watchdog, or one that starts after the fonts are loaded.
   - ~~**B2. `whispy/utils/plotting.py:165-169` (at `6b46e3c`) reads a config with a bare `yaml.safe_load`, not with `read_config`, so a duplicate key there is not found.**~~ **DECLINED** by the owner, 2026-12-23 [read only] (11)
     The setup cell reads the same config with `read_config` and refuses a duplicate key.
   - ~~**B3. `.claude/backlog/repro/item-12/tests_mutate.py` mutation 19 prints `SKIP (2 matches)`: its old string occurs twice in `whispy/runners.py`, so the mutation never runs.**~~ **DECLINED** by the owner, 2026-12-23 [measured] (18)
     The repro programs have done their work.
     `tests_mutate_2.py` seems to have a fixed version.
   - ~~**B4. `results_checks.py` section 7 needs `P` from section 1, so it cannot run alone.**~~ **DECLINED** by the owner, 2026-12-23 [measured] (3)
     The repro programs have done their work.

   **Group C: docs.**

   - ~~**C1. Small mismatches between the docs and the code.**~~ **DECLINED** by the owner, 2026-12-23 [read only]
     The two parts that are left cause no wrong result.
     ~~`docs/USER_MANUAL.md` section 10 shows the timestamp as `20260707-143000`, the code writes `20260707_143000` (2).~~ **DONE** (branch `cleanup`, 2026-12-23)
     `CLAUDE.md` says a hidden question has the answer `None`, but `pandas.DataFrame(rows)` makes it `NaN`; the CSV shows an empty cell either way (30).
     `abx_summary` groups by `section_name`, but the ABX plot labels are `block_name / section_name` when a `block_name` column exists (27).

   One fix per branch.
   Strike an entry through here when it closes, with the branch and the date.

14. **Found while the user manual was compared with the code, 2026-12-23, branch `cleanup`: 13 entries in 3 groups.**
   Source: four read-only audits of the whole repository against `docs/USER_MANUAL.md`.
   The manual now describes the behaviour as it is, so a fix of A1 to A6 also changes the manual.
   Grades: *reproduced* means that a program in `.claude/backlog/repro/item-14/` shows it; *measured* means that an audit ran it and gave the result; *read only* means that nobody ran it.
   Run the programs from the repo root as `conda run -n whispy python .claude/backlog/repro/item-14/<file>`: `kernel_interrupt.py` for A1, `checks.py` for A2, A4, A5, A6 and B1.

   **Group A: a participant or a researcher can meet it.**

   - ~~**A1. An interrupt of the notebook kernel does not end a cell that waits for a window: the window stays, the cell stays busy and `host.close()` in the next cell never runs.**~~ **DONE** (branch `interrupt-ends-test`, 2026-12-23) [reproduced in a real ipykernel with offscreen Qt; not yet on a real display]
     Python handles the signal only inside a Qt callback, where the `KeyboardInterrupt` is printed and lost, and the `QEventLoop` in `_BaseUIWindow.wait_until_closed` (`whispy/ui/base.py`) goes on.
     `whispy/runners.py` and `CLAUDE.md` promise that the window closes; `tests/test_runners.py` raises the exception from the trial and so does not see it. Item 12 A6 also assumes that the interrupt arrives.
     Done: `wait_until_closed()` takes the signal during the wait, closes the window, also a shared host, and raises `KeyboardInterrupt`; `tests/test_interrupt.py` sends real signals.
     Needs a person: one interrupt in VS Code.
   - ~~**A2. `run_staircase` with a staircase that already has trials goes on without a message: a stopped run continues with the old answers, a finished one shows 0 trials and returns the old rows.**~~ **DONE** (branch `refuse-used-staircase`, 2026-12-23) [reproduced: 11 trials shown and 16 rows after a stop in trial 6; 0 shown and 16 rows after a finished run]
     Closed: `Staircase.run` and `run_staircase` refuse a staircase that already has trials with a `RuntimeError` that says what to do, before a window opens; a `parent` is closed as after any error, the old rows stay in `staircase.get_results()` and none is written to the new file. Tests in `tests/test_staircase.py` and `tests/test_runners.py`.
     A re-run of the test cell saves the rows of the last participant as new results; after a finished run the new CSV is empty.
     Fix direction: start each run from the initial state, or refuse a used staircase with an error that says what to do.
   - ~~**A3. The consent form offers "No (abort the listening experiment)", but no full experiment reads the answer: the test starts.**~~ **DECLINED** by the owner, 2026-12-23 [measured with a simulated participant: 16 ABX trials after a "No"]
     The consent form is a formality: a participant who comes to the study consents, so whispy needs no automation that ends the session. The user manual says that the answer is only saved.
   - ~~**A4. A sound that cannot be played gives no message at all: the participant hears silence, can submit, and a normal row is saved.**~~ **DONE** (branch `no-silent-playback`, 2026-12-23) [reproduced for ABX with a failing `sounddevice.play`]
     Every test UI plays through `_BaseUIWindow._play_stimulus`, which prints a failed play below the cell (id, screen, reason; the 1st, 10th, 100th, ... per sound and run), and `check_stimuli` stops if there is no output device or if it refuses the channels or the sampling rate. A row is still saved without a mark.
     The errors are swallowed on purpose so that a participant is never blocked, but only `debug=True` prints them. A WAV with more channels than the device also passes `check_stimuli`.
     Fix direction: print or log each failed play, and test the output device against the sampling rate and channels in the setup cell.
   - ~~**A5. A MUSHRA section whose `attribute:` is not under `attributes:` passes the pre-flight check and `mushra_screens`, and stops with a bare `KeyError` at that screen, after welcome and consent.**~~ **DONE** (branch `check-before-first-screen`, 2026-12-23) [reproduced]
     `mushra_screens` refuses it with the section and the closest name; `whispy.check_experiment` in the setup cell reports it with all other mistakes of all configs (every key, value and missing setting).
     Fix direction: check it in `mushra_screens`, with an error that names the section and the known attributes.
   - ~~**A6. The participant id window accepts letters such as Ö, but `_sanitize` in `whispy/utils/results.py` drops them: `ÖPo1` and `ÜPo1` both save as `abx_Po1_...`.**~~ **DONE** (branch `results-ids`, 2026-12-23) [reproduced; no file is overwritten]
     The letters stay in the file name.
     Fix direction: keep Unicode letters in the file name, or write them as ASCII (Oe, Ue).
   - ~~**A7. `welcome.yml` and `thanks.yml` are read only after the window is open, so a mistake in them leaves an empty fullscreen window.**~~ **DONE** (branch `check-before-first-screen`, 2026-12-23) [measured with `mesage:` in place of `message:`]
     The setup cell checks both with `check_experiment(info_screens=...)`; the comments at `fullscreen:` say that only the building block reads it.
     Fix direction: read both in the setup cell. Their `fullscreen:` key has no effect with `parent=host`; the comment does not say so.
   - ~~**A8. A slider in scale testing gives whole numbers only: `scale_range: [0, 1]` has two values, and `[0, 0.5]` silently becomes 1 to 5.**~~ **DONE** (branch `check-before-first-screen`, 2026-12-23) [measured]
     A `scale_range` that is not two whole numbers, and a slider with two positions, are refused; the comment says that a slider moves in whole numbers.
     `configs/scale_testing.yml` calls the slider continuous.
   - ~~**A9. A matriculation number loses its leading zeros: `0012345` is saved as `12345.0`.**~~ **DONE** (branch `results-ids`, 2026-12-23) [measured]
     The field has `type: text`.
     Fix direction: `type: text` in `questionnaire_consent.yml`.

   **Group B: a comment or a text is wrong.**

   - ~~**B1. `configs/drag_and_drop_mushra.yml` calls `block_name` optional; without it the scheduler raises `IndexError: list index out of range`.**~~ **DONE** (branch `check-before-first-screen`, 2026-12-23) [reproduced]
     `ExperimentScheduler` calls such a block `Block <n>`, `n` being its place in the config.
     Fix direction: make it optional in `ExperimentScheduler`, as the comment says.
   - ~~**B2. Wrong comments in the configs.**~~ **DONE** (branch `check-before-first-screen`, 2026-12-23) [read only, except where noted]
     Each comment was compared with the code and corrected.
     `abx.yml`: `seed: 0` does not say that every participant gets the same order and that `null` gives a new one [measured]; "narrower content area" is lower, not narrower; the notebook no longer fills in the progress.
     `staircase_n_afc.yml`: "first `big_steps` reversals" means `reversals_for_big_step`; `n_choices` "must match the trial below" is stale.
     `scale_testing.yml`: the per-stimulus lists do not replace `questions:`, which must stay as the fallback [measured].
     `design.yml`: `submit_hint_spacing: 16` has no effect below `task_spacing: 24` [measured in ABX]; `screen` and `window_size` cannot be overridden per test in a full experiment [measured].
     `thanks.yml`: its counterpart is `welcome.yml`, not `participant_id.yml`.
   - ~~**B3. Stale texts in the notebooks and the README.**~~ **DONE** (branch `notebook-texts`, 2026-12-23) [read only]
     Done in the scope set by the owner; the README stays as it is.
     Scope set by the owner, 2026-12-23: correct the MUSHRA text and the spelling, name `bipolar_slider` in the scale testing notebooks. The README and its picture stay as they are (the consent form is a template).
     Both MUSHRA notebooks say that Continue is enabled once everything was heard; every tile must also be dragged.
     The scale testing notebooks do not name `bipolar_slider`. "intervall" and "threshhold" are misspelled.
     The README says that the participant stays anonymous, but the consent file holds the full name beside the id; its session picture has no participant id window.

   **Group C: plots.**

   - ~~**C1. The MUSHRA response time plots count two screens of one split section as one, because the results have no `trial_id`.**~~ **DECLINED** by the owner, 2026-12-23 [measured: 2 screens, 1 kept; only for sections with more than 7 sounds]
     Only for sections with more than 7 sounds; the results file and the rating plots are correct.

   One fix per branch.
   Strike an entry through here when it closes, with the branch and the date.

15. **Defects noticed while the branches of 2026-12-23 were worked and tested together.**
   Source: the sessions of that day; merge base `e7e2109`.
   Repro for A2 and B1: `.claude/backlog/repro/item-15/defects.py`.

   **Group A: wrong or lost data, or a window that stays.**

   - ~~**A1. The results do not mark an answer that was given without sound.**~~ **DECLINED** by the owner, 2026-12-23 [measured: every play failed, 1 normal ABX row]
     The setup cell checks the output device and a failed play is printed below the cell, so a sound fails only if something breaks during a session. A new column in every results file is not worth that.
     The warning below the cell names a sound at the 1st, 10th, 100th, ... failure, so not every affected screen.
     Fix direction: a column such as `played` in the results of all four tests. This changes the format of the results files, so the owner decides.
   - ~~**A2. Running the welcome cell of a full experiment twice leaves a fullscreen window that `host.close()` does not close.**~~ **DONE** (branch `window-fixes`, 2026-12-23) [reproduced offscreen: 1 `ExperimentHost` still visible]
     A new `ExperimentHost` closes the one that is still open.
     The second run binds `host` to a new window, and nothing holds the first one.
     Fix direction: a new `ExperimentHost` closes the one that is still open.
   - ~~**A3. Each refused Submit opens one more hint window, and the hints stay open over the next trial.**~~ **DONE** (branch `one-popup-per-screen`, 2026-12-23) [found by the owner in JupyterLab; reproduced: 5 clicks, 5 windows, all 5 open after the trial]
     One popup per screen in all six UIs; it closes with the trial.
   - ~~**A4. Python can crash (segmentation fault) when a window that was just closed is freed while the next one gets the focus.**~~ **DONE** (branch `one-popup-per-screen`, 2026-12-23) [seen once in the suite; repeatable with `gc.collect()` in the event filter]
     The windows closed last are kept alive (`_recently_closed`).

   **Group B: small.**

   - ~~**B1. A refused staircase run leaves an empty results file.**~~ **DECLINED** by the owner, 2026-12-23 [reproduced: 0 bytes]
     An empty file is harmless, and the plots name the cause.
     `ResultsAutosaver` reserves its path at construction, before `run_staircase` refuses the used staircase.
     Fix direction: remove the reserved file if nothing was saved.
   - ~~**B2. `rt` is measured with `time.time()`, so a correction of the computer clock during a trial gives a wrong or negative `rt`.**~~ **DECLINED** by the owner, 2026-12-23 [read only]
     Too rare: the clock must be corrected during a trial.
     Fix direction: `time.monotonic()` in the four test UIs and in `Staircase`.
   - ~~**B3. ipykernel 7.2.0 with an active Qt loop can leave a cell waiting until the next message arrives.**~~ **DECLINED** by the owner, 2026-12-23 [measured by the session of `interrupt-ends-test`, with `%gui qt6` alone and no whispy: 24 of 25 cells sent back to back did not end within 1 s]
     Not whispy, and a full experiment ran through in JupyterLab.
     It could stop "Run All" between two cells. Not seen in VS Code yet.
   - ~~**B4. A hint window has a dark stripe above and below its content on macOS in dark mode.**~~ **DONE** (branch `one-popup-per-screen`, 2026-12-23) [found by the owner; reproduced on macOS: edge color `#323232`]
     The window has the background color of its content.

16. **Two small defects noticed while the entries of items 12 to 15 were fixed, 2026-12-23** (base `968aff6`).
   Source: the sessions of `results-ids` and `window-fixes`.
   Done when: each entry is fixed or declined.

   - **A1. Staircase levels written as plain numbers in quotes (`"1"`, `"2"`, `"10"`) give a named axis from memory and a numeric axis from the CSV, and the threshold line is then in the wrong place in the plot of the CSV.** [measured by the session of `results-ids`]
     The CSV cannot show the difference between `"1"` and `1`; levels without quotes are correct.
     Fix direction: decide the axis from `level_index` and `level` together, or refuse such levels in `check_experiment`.
   - **A2. `DragAndDropMUSHRA.get_results()` gives a tile that was never placed the minimum of the scale as its `rating`, before Continue and with `debug=True`; ScaleTest gives `None` there.** [measured by the session of `window-fixes`]
     In a normal run the gate prevents it.
     Fix direction: `None` for a tile that is not in `_placed_once`.
