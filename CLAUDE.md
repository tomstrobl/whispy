# CLAUDE.md

Guidance for Claude Code and other agents working in this repository.

## What this is

`whispy` is a config-driven Python toolkit for listening tests (perceptual experiments).
PyQt6 windows present the tests, `sounddevice`/`pyfar` play the stimuli (or OSC messages go to external audio software), and YAML files describe everything else.
Experiments are driven from Jupyter notebooks in `examples/`.

The users are researchers who edit YAML and press "Run All"; many know little Python.
The rule that follows from this: **a new behaviour is a new config key with a safe default, never something the user must change in Python.**

## Repository and branches

- `origin` is this fork (`tomstrobl/whispy`); `upstream` is `f-brinkmann/whispy`, where releases happen.
- **Nothing agent-related may reach upstream**: not `CLAUDE.md`, not `.claude/`, not `.claude/` lines in `.gitignore`, and no commit message that mentions them.
  Never open an upstream pull request from `main`. Cut a branch from `upstream/main`, bring the work over without those paths as one squashed commit, and check `git log upstream/main..HEAD --name-only` before pushing.
- Version history is `HISTORY.rst` (0.2.0 is unreleased; `pyproject.toml` still says 0.1.0). Never edit it: the author writes it by hand.

## Commands

Use the `whispy` conda environment (Python 3.13, built with `pip install -e .`). The base Anaconda Python cannot load PyQt6 on this machine.

```bash
conda run -n whispy python -m pytest -q        # about 1350 tests, about 20 s, no display or sound device needed
conda run -n whispy python -m pytest tests/test_staircase.py -q
conda run -n whispy python -m pip install -e . # after changing dependencies in pyproject.toml
```

There is no linter, formatter, type checker or CI. `pytest` is the only automatic check.
The tests cannot judge how a window looks, how a layout scales, or how anything sounds: say so when a change needs a person to look or listen.

## Layout

```
whispy/
  experiment_scheduler.py   ExperimentScheduler: experiment: block -> randomized screen dicts
  staircase.py              Staircase: adaptive up/down rule, simulate_staircase (dry run); no Qt or audio imports
  checks.py                 check_experiment: every config of a session, checked before the first window
  screens.py                mushra_screens, abx_screens, scale_test_screens, staircase_screen: config -> screen dicts
  runners.py                run_mushra, run_abx, run_scale_test, run_staircase: show the screens in one window, collect the results
  interfaces/               StimuliHandler (ABC), SoundDevice, OSCHandler, build_stimuli_handler()
  ui/base.py                _BaseUIWindow, ensure_qapplication, resolve_screen, build_progress_widget
  ui/                       ExperimentHost, InfoWindow, Questionnaire, DragAndDropMUSHRA, NAFC, ABX,
                            ScaleTest, ParticipantID
  utils/                    read_config, load_design, results.py (saving), stimuli_checks.py (check_stimuli), config_checks.py (every config key and its allowed values), summaries.py (abx_summary, scale_test_summary), plotting.py, _markdown.format_markdown
configs/                    one self-contained YAML per experiment, design.yml (shared look),
                            welcome.yml, thanks.yml, questionnaires/
examples/                   building_block_<test>.ipynb, full_experiment_<test>.ipynb,
                            demo_stimuli/<test>/ (WAVs and their generator script), results/ (git-ignored)
tests/                      headless pytest suite
docs/                       USER_MANUAL.md
.github/images/             only the pictures that the README and the manual show
```

## How an experiment runs

1. A notebook reads one config (`configs/<test>.yml`) and calls `build_stimuli_handler(config, stimuli_dir)`, which picks `SoundDevice` or `OSCHandler` from the config's `output:` key.
2. Something produces **screen dicts**, one per window content:
   - `whispy.mushra_screens(cfg)` for MUSHRA (it runs `ExperimentScheduler` and returns a list with plain Python ids),
   - `whispy.scale_test_screens(cfg)` for scale testing (it runs the scheduler and expands each section into one screen per stimulus),
   - `whispy.Staircase.from_config(cfg)` for staircase N-AFC (its default `build_screen` is `whispy.staircase_screen(cfg, level)`),
   - `whispy.abx_screens(cfg)` for ABX.
   Screen building lives once, in `whispy/screens.py` and `Staircase.from_config`: change it there, never in a notebook.
3. A run function shows the screens one after the other: `whispy.run_mushra`, `run_abx` and `run_scale_test` take `(screens, handler, config)`, `whispy.run_staircase` takes `(staircase, handler, config)`.
   For each screen a UI class shows it, blocks until it is submitted, and returns a DataFrame from `get_results()`; the run function collects the rows and returns one DataFrame.
4. The notebook saves a CSV (the full experiments pass `after_trial=autosaver.save` to the run function).

The run loop lives once, in `whispy/runners.py`: change it there, never in a notebook.
All four functions share these rules (`_run_screens` owns them; `run_staircase` repeats them around `Staircase.run`):

- `parent=host` uses that open window and leaves it open after the run; without `parent` the function opens an `ExperimentHost(design=<the config's ui: block>, replace_open=False)` and closes it after the run.
- Any `BaseException` (also a kernel interrupt, a failing `after_trial`) closes the window, also a `parent`, and is raised again. The close itself cannot raise, and it ends the trial shown in the window.
- After such an error the rows of the completed screens are in `error.partial_results` (for a staircase they stay in `staircase.get_results()`).
- A window that is closed during a screen, or is not open when it is shown (a `parent` that was closed before), raises `whispy.WindowClosedError` in the same way: the default trial functions check `window.released`, which only `unblock()` (Submit or Continue) sets, so an unanswered screen never gives a row.
- A run needs a new `Staircase`: `Staircase._require_unused()` raises a `RuntimeError` when it already has trials, in `Staircase.run` and in `run_staircase` before a window opens (a `parent` is closed). A manual `next_screen()`/`update()` loop is not checked.
- Optional hooks: `after_trial(results)` after every screen, `run_trial(screen, parent)` to replace how one screen is shown (it returns the screen's rows, or for the staircase a bool or `(correct, rt)`), `debug=`.
- `run_mushra` shows an `InfoWindow` before each screen with `block_changed`; the text is `ui.block_message` in the MUSHRA config (`null` shows none, a broken template falls back to the default).

`whispy.simulate_staircase(cfg, p_correct=None, seed=0)` runs a staircase config with a simulated listener and returns the finished `Staircase`; the staircase notebooks use it as the dry run.

### Screen dict contracts

Every UI copies `block`, `section`, `trial_id`, `block_name`, `section_name` into its results, takes the prompt from `task`, and shows a progress bar from `progress: {current, total}`.

| UI | Keys it needs | Who builds it |
|---|---|---|
| `DragAndDropMUSHRA` | `reference` (or `None`), `test` (list of ids), `attribute` | `mushra_screens` through `ExperimentScheduler` |
| `NAFC` | `test` (one id per interval), `correct` | `Staircase` through `build_screen(level)`, by default `staircase_screen` |
| `ABX` | `a`, `b`, optional `x` (drawn at random if absent) | `abx_screens` (seeded X, repetitions, shuffle) |
| `ScaleTest` | `stimulus`, optional `questions` (overrides the config's list) | `scale_test_screens`, by expanding scheduler screens into one stimulus each |

`ExperimentScheduler` calls a block without a `block_name` `Block <n>` (its place in the config, not in the run).
It also sets `block_changed`, `section_changed` and `progress`, and splits a section into several screens above `max_conditions_per_gui` (7).
`Staircase.next_screen()` adds `progress` with `total = max_trials`, an upper bound.

### Result shapes

- `NAFC.get_results()`: one row; `choices`, `correct`, `selected`, `correct_bool`, `rt`.
- `ABX.get_results()`: one row; `a`, `b`, `x`, `correct` and `selected` as `"A"`/`"B"`, `correct_bool`, `rt`.
- `DragAndDropMUSHRA.get_results(results)`: long form, one row per test stimulus; all screen keys except `progress`, plus `rating` (tile position decoded to the attribute's `values` scale) and `rt`.
- `ScaleTest.get_results(results)`: long form, one row per question; `stimulus`, `question`, `prompt`, `scale_type`, `interaction_method`, `scale_min`, `scale_max`, `answer`, `rt`.
- `Questionnaire.get_results()`: one row per question; `section`, `question`, `prompt`, `type`, `required`, `answer` (`None` for a hidden question).
- `Staircase.get_results()`: one row per trial; `trial`, `level_index`, `level`, `correct`, `step`, `reversal`, `rt`.

MUSHRA and ScaleTest accumulate: pass the running DataFrame back in.

## Configuration

- `read_config()` is the only loader. It returns a `dict` or `list` unchanged, so one combined config is read once and handed whole or in slices to several consumers. It always reads UTF-8 (the configs contain non-ASCII characters and Windows defaults to cp1252).
- `configs/design.yml` is the single source of the look and of the shared layout keys. `load_design(overrides)` merges a UI's `ui:` block over it; `None` values are ignored. Wording, behaviour and deliberate per-experiment overrides live in each experiment's `ui:` block.
- Every experiment config is self-contained: `output:`, `SoundDevice:`, `OSCHandler:`, `ui:`, and the blocks its test needs (`test:`, `trial:`, `pairs:`, `experiment:`, `attributes:`, `questions:`, `staircase:`). There is no standalone stimuli, attributes or experiment file.
- A class given no config falls back to the package default, resolved from its module's `FILEPATH` (`configs/staircase_n_afc.yml`, `abx.yml`, `scale_testing.yml`, `drag_and_drop_mushra.yml`, `questionnaires/questionnaire.yml`).
- The newer UIs (`NAFC`, `ABX`, `ScaleTest`) read every key with `.get(key, default)`. `DragAndDropMUSHRA` and `Questionnaire` index keys directly, so their configs must carry them: `autoplay_reference` and `autoplay_delay` for MUSHRA; `questionnaire_size`, `section_fontsize`, `section_spacing`, `width_text_response`, `width_numeric_response`, `text_box_number_of_lines` for every questionnaire.
- The questionnaires set their own `question_fontsize` and `question_spacing`; `design.yml` holds different values under the same names for ScaleTest. Do not remove the questionnaire overrides.
- Sizes: each on-screen text has its own `*_fontsize` key. `NAFC`, `ABX` and `ScaleTest` scale fonts and buttons with window height through `_scale_factor()` (1.0 at 600 px, never smaller). The content area is `content_area_size: [x%, y%]` of the window, clamped by `_BaseUIWindow._resolve_area_size()`. `_BaseUIWindow._resolve_vertical_offsets()` places it for `NAFC`, `ABX` and `ScaleTest`: `content_top_share` of the free height goes above it, and the progress bar drops by up to 24 px into what is left below, so the content is never taller than the window.
- Stimulus ids are written into the results. Demo configs use numbers; real ones should use descriptive names.
- Every key in a config has an inline comment. Add one for a new key, in `design.yml` if it is a look or shared layout key, else in the experiment config.

### Everything is checked before the first screen

A mistake in a config must stop the notebook in its setup cell, never at a later screen and never silently.
- `whispy.check_experiment(test, config, stimuli_dir, info_screens=, participant_id=, questionnaires=)` (`whispy/checks.py`) is the one call: `test` is `'abx'`, `'mushra'`, `'scale_test'` or `'staircase'`.
  It checks `design.yml` and every config it is given, runs `check_stimuli` and the screen builder, and raises one `ValueError` with all problems of all files. It opens no window and needs no `QApplication`.
  `whispy.ui.check_info_screen`, `check_participant_id` and `check_questionnaire` check one file alone, for a building block.
- The rules live once, in `whispy/utils/config_checks.py`: a table per block (`DESIGN_KEYS`, `ABX_TEST_KEYS`, ...) maps each key to a rule, a function that returns `None` or the text that says what is allowed.
  **A new config key needs an entry in its table**, or the check refuses it as unknown (it suggests the closest key).
  `tests/test_config_keys.py` reads the source and fails when the code reads a key that no table has, when a table has a key that no code reads, and when a key that a window reads with `[...]` is not in the `..._REQUIRED_UI_KEYS`.
- What breaks the structure (an undefined `attribute:`, a section without `test`, bad `questions:`, an empty `trial.task` or level) is also refused by the builder itself (`schedule_problems`, `attribute_problems`, `question_problems`), so a notebook without the check finds it too.
- `load_design` ignores an empty value in a `ui:` block, so the check accepts one there; in `design.yml` itself an empty value is refused, except for the keys in `_EMPTY_IN_DESIGN`.
- The failsafe at run time stays: the check runs before the participant sits down, the defaults protect the participant after that.

## Qt patterns that must hold

- **One `QApplication` per process**, created by `ensure_qapplication()` and kept in a module global; inside IPython it enables the `qt6` event loop. Windows are built and dropped many times in one kernel.
- **Blocking is a private `QEventLoop`** in `wait_until_closed()`. Submit or Continue calls `unblock()`, which ends the trial and releases that loop; the window stays open. Closing is the caller's explicit `close()`.
- **An interrupt ends the wait**: `wait_until_closed()` runs its loop inside `_InterruptGuard` (`ui/base.py`), which replaces the `SIGINT` handler for the time of the wait, wakes Python every 100 ms and puts the old handler back.
  On an interrupt it closes the window, also a shared host, and raises `KeyboardInterrupt`, for every blocking window.
  A screen shown directly in a cell (welcome, participant id, consent) has no run function that could close the window, so this is where it happens; the notebook then starts again from the top.
  `tests/test_interrupt.py` sends real signals in a subprocess.
- **Closing is guarded** by `_allow_close`, false unless `debug=True`. `debug=True` also enables the close button and relaxes the gates below.
- **Host sharing**: any UI given `parent=` swaps its central widget into `parent._host` instead of opening a window. `ExperimentHost` is an empty host opened once per full experiment; every screen gets `parent=host` and the thank-you cell closes it. The run functions in `whispy/runners.py` close the host in `except BaseException` so an error never leaves an unclosable fullscreen window. In a full experiment every cell that can fail on the config (setup, screen building, the staircase dry run) runs before the welcome cell opens the host, so it needs no guard.
  A new `ExperimentHost` closes the one that is still open (the welcome cell run twice), after it is visible itself (`_replace_open_host()`, which holds a weak reference). The run functions open theirs with `replace_open=False`: they leave the notebook's host open and always close their own.
  Host sharing assumes the shared `window_size: fullscreen`: each UI lays out from its own config's size while the host keeps its own.
- **Key handling is an application-level event filter owned by the current trial**, installed in `__init__` and removed in `_end_trial()`. A `keyPressEvent` override would deliver keys to the first instance that owns the host. Keys: N-AFC `1`-`9` and Enter; ABX `A`/`B`/`X` or `1`/`2`/`3`, arrows, Enter; ScaleTest Space or `P`, Enter; MUSHRA `R`.
  An auto-repeat of a key the trial owns is consumed without acting, so a held key is one press; other keys (a slider's arrows) keep their auto-repeat.
- **`self.screen` is the trial dict** in every test UI and shadows `QWidget.screen()`. Call `QWidget.screen(widget)` unbound, as `base.py` does.
- **Gates before submit**: N-AFC every interval heard (tracked per button, since two buttons may share an id); ABX A, B and X played; ScaleTest stimulus played and every scale touched; MUSHRA every tile including the reference activated and every test tile dragged onto the scale at least once (or double-clicked to the neutral value; a click alone moves a staged tile onto the minimum, so position cannot tell a rating from a tile only listened to); Questionnaire every visible required question answered. A failed gate opens a non-blocking `InfoWindow` with `screen_of=self`, so it opens on the test window's monitor, centered on it (`tests/test_popup_screen.py` checks this with two simulated monitors).
- **A screen has one popup at most**: every UI opens its hint or description with `_BaseUIWindow._show_popup()`. The same text again brings the open popup to the front, another text replaces it, and `_end_trial()` closes it.
  Enter closes it: `InfoWindow.eventFilter`, which `_show_popup()` installs in front of the trial's filter. An Enter that goes to the test window counts too where the class sets `_enter_submits = True` (N-AFC, ABX, ScaleTest); elsewhere it can belong to a text field. A new UI whose key filter submits on Enter sets it too.
- **A closed window stays alive for a while** in `_recently_closed` (`ui/base.py`): freed by the garbage collector during the change of focus to the next window, it crashes the process.
- **Every trial end goes through `_end_trial()`**: the base stops the playback (`_stop_stimuli_playback()` swallows errors so a failing handler cannot block the participant), and a test UI extends it to stop its timers and remove its key filter.
  `unblock()` and `closeEvent` call it.
  A trial in a shared host gets no close event of its own, so the host remembers it as `_shown_ui` until its `unblock()`, and closing the host ends it.
  Ending is not answering: only `unblock()` sets `released`.
- **Monitor selection**: `screen:` in `design.yml` (`primary`, `cursor`, an index or a name), resolved by `resolve_screen()`, which falls back to the primary screen for any invalid value. A visible host stays on its screen.
- **Prompts are Markdown**, always passed through `format_markdown()` and shown with `Qt.TextFormat.MarkdownText`. Word-wrapped labels get a fixed width so their height is computable.
  Qt's Markdown reader makes each hand line break a paragraph with a margin, so a hand-broken line sits farther from the next one than a wrapped line. `InfoWindow` shows the rich text of `_markdown_document()` (`ui/base.py`), which moves that margin into the distance after each line so both have the same pitch, and wraps a long line at `info_max_text_width` average characters (`design.yml`, `null` for the screen width). The other UIs still use `MarkdownText`; use the helper there too when their prompts wrap.
- **Failsafe over strict at run time**: a bad config value, a broken progress template, an unknown screen, a failing `play()` or `stop()` falls back to a default. Hard errors belong before a participant is seated: in `check_experiment`, and at load time (`SoundDevice`, `ExperimentScheduler`, the screen builders, `Staircase`).

## Audio

- `StimuliHandler` has `play(stimulus)` and `stop(stimulus=None)`. New backends subclass it and get a branch in `build_stimuli_handler()`.
- `SoundDevice(stimuli, base_dir, loop)` needs both arguments, loads every WAV at construction, and raises one `ValueError` listing every problem: a missing or unreadable file, a file cut off before the end its WAV header declares, a clipping file (`max(abs) >= 1`), mixed sampling rates. `stimuli_handler` is a required argument of `NAFC`, `ABX`, `ScaleTest` and `DragAndDropMUSHRA`; `None` raises a `TypeError` from `require_stimuli_handler()` in `ui/base.py`, before a window is built, that names the UI and `build_stimuli_handler(config, stimuli_dir)`.
- `whispy.utils.check_stimuli(config, stimuli_dir, required_ids=None, strict=False)` is the pre-flight check of the stimuli; `check_experiment` runs it with `strict=True` in every test notebook's setup cell, before the handler is built. It prints a report and returns a bool, or raises `ValueError` when `strict`. It follows `output:`, and it reads the ids an experiment uses from `pairs:`, a list-shaped `experiment:` and `trial.standard`/`trial.levels`, and it reports an empty (`None`) id in any of them except a section's `reference`, since `abx_screens` and `staircase_screen` refuse one too. The file rules live once, in `whispy/utils/stimuli_checks.py` (`_load_audio_stimuli`), and `SoundDevice` loads through it: change a rule there, never in a notebook.
- `check_stimuli` also asks the current output device (`_check_output_device`, only with `output: sounddevice`) whether it can play the channels and sampling rate of every file; it prints the device's name.
  A refusal and no output device are problems; a check that cannot run for another reason prints a note and passes.
  `SoundDevice` itself does not ask, so a handler can be built on a computer without a device.
- A used id is looked up as it is, then as text (`1` finds `"1"`), by `_find_stimulus_id` in `whispy/utils/stimuli_checks.py`: `play()` of both handlers and `check_stimuli` use it, so what the check calls defined is what plays. The UIs do not retry.
- A failing `play()` never reaches the participant, but `_BaseUIWindow._play_stimulus()` (`ui/base.py`, the one way a test UI plays) prints it to stderr, also without `debug`: stimulus id, screen number and reason.
  Failures are counted per sound and reason on the host window, so once per run, and only the 1st, 10th, 100th, ... is printed.
- `OSCHandler` only sends. `stop()` sends `stop_address` if one is configured and otherwise does nothing.
- The `OSCHandler:` rules (every `address` and `stop_address` starts with `/`; `args` and `stop_args` are a list, or one value that becomes a one-item list, never split into characters) live once, in `_check_osc_block` in `whispy/utils/stimuli_checks.py`.
  `OSCHandler.__init__` sends from its result and `check_stimuli` reports its problems: change a rule there.
- Notebooks use `loop=True` for MUSHRA and `loop=False` for the other tests.

## Results and plots

- `save_results(results, name, results_dir="results", participant_id=None)` writes `<name>_<id>_<YYYYMMDD_HHMMSS>.csv`, or `<name>_<NNNN>_<timestamp>.csv` with the smallest number not yet used for that name when there is no id. It never overwrites.
- `ResultsAutosaver(name, participant_id=...)` reserves that path at construction; `save(results)` rewrites it atomically after each trial. In the full experiments it is the results file. `Staircase.run(run_trial, after_trial=autosaver.save)` hooks it into the staircase.
- `results_dir` is relative to the working directory. Notebooks run from `examples/`, so files land in `examples/results/`.
- The participant id is an in-memory value from the `ParticipantID` window (`configs/participant_id.yml`), which a full experiment shows after the welcome screen and before the consent questionnaire. It appears only in file names: no state file, no results column.
  Its letters stay in the file name in every language (`_sanitize`, composed as NFC, so both ways to type an `Ö` give one name); any other character becomes `_`.
  The window refuses an empty field and an answer that does not match its field's `pattern`; `check_experiment(participant_id=...)` checks the patterns in the setup cell, and at run time a broken pattern accepts every answer.
  The consent questionnaire does not ask for the id. `participant_id_from_consent()` stays for a questionnaire of the user's own that asks `pid_1`..`pid_4`.
- A results CSV is read only by `_load` in `whispy/utils/summaries.py`: the columns with stimulus or question ids come back as text exactly as written (only an empty cell is missing), and `level`, `block_name`, `section_name` and `attribute` stay numbers unless that would lose something (`01`, `NA`). A new id column goes into `_ID_COLUMNS`.
- Ids are ordered only by `_sorted_ids` (numeric if every id is a number, else by text), and labels made of two ids by `_pair_labels` in `plotting.py`.
- `Plotting().plot_*()` takes a DataFrame or a CSV path, saves a PNG to `<results_dir>/plots/` unless `save=False` (never overwriting: `_2`, `_3` as for CSVs), and only draws when given `ax=`. ABX accuracy uses Wilson intervals. There are no plots for scale testing.
- `whispy.abx_summary(results)` and `whispy.scale_test_summary(results)` return the table a notebook shows after the run; they take a DataFrame or a CSV path too.
  `abx_summary` has one row per pair plus `overall`, with `n`, `n_correct`, `percent_correct` and the Wilson interval `ci_low`/`ci_high` in percent; `scale_test_summary` is the mean answer per stimulus and question.
  Correctness is read once, by `_correctness()` in `summaries.py`, which `Plotting` also uses: `correct_bool` must be `True`/`False` (any case), `1`/`0` or empty (incorrect), any other value raises a `ValueError`; without the column, `selected == correct` is used.
  They live in `whispy/utils/summaries.py`, with `wilson_interval`, which `Plotting` also uses: change a summary there, never in a notebook.

## Tests

- `tests/conftest.py` sets `QT_QPA_PLATFORM=offscreen` before Qt is imported and provides `StubHandler` (records `play` and `stop`), `pump()` (processes pending Qt events), `configs`, an automatic `output_device` fixture (a fake device for `sounddevice.query_devices` and `check_output_settings`, so no test asks a real one), and minimal `abx_screen` and `nafc_screen` dicts.
- UI tests construct with `blocking=False`, drive the private handlers (`_on_play_clicked`, `_on_submit_clicked`, ...), call `pump()`, then assert. They use the real files in `configs/`, so a config change can break a test.
- Run-loop tests (`tests/test_runners.py`) replace `_BaseUIWindow.wait_until_closed` with a simulated participant that answers each blocking window through the private handlers, so the real loops run headless from start to end.
- Key tests (`tests/test_keyboard.py`) send `QKeyEvent`s with `QApplication.sendEvent`, so the real application-level filters run. The newest live trial owns the keys: a second window built only for comparison must call `_remove_key_handling()` first.
- OSC tests (`tests/test_stimuli_handlers.py`) replace `SimpleUDPClient` with a recording client; nothing is sent.
- Plot tests force the `Agg` backend and write to `tmp_path`.
- A new UI behaviour gets a headless test; a new `plot_*` gets a smoke test; a new summary gets value tests in `tests/test_summaries.py`.

## Notebooks

- Each test has a `building_block_<test>.ipynb` (config, run, save; the copy-paste source) and a `full_experiment_<test>.ipynb` (setup check with no window open, then welcome, participant id, consent, test, thank-you in one `ExperimentHost`, autosaving). The two share most cells: change both.
- In a full experiment no code cell above the welcome cell may open a window or use `host`: a bad config or stimulus set must stop the notebook before the participant sees anything. `tests/test_notebooks.py` checks the cell order (it reads the notebooks, it does not run them).
- The setup cell of a full experiment calls `whispy.check_experiment` with every config that the notebook reads, the setup cell of a building block with its own config; `tests/test_notebooks.py` checks this.
  A new question type goes into `SUPPORTED_QUESTION_TYPES` (`utils/config_checks.py`) too.
- Imports: a full experiment has all of them at the top of its setup cell, so a failing import stops it before the participant arrives (`tests/test_notebooks.py` checks this).
  A building block imports in the cell that needs the name, so a pasted cell works alone.
- They are committed without outputs.
- Paths are relative to `examples/` (`../configs/...`, `demo_stimuli/<test>`), so the folder stays flat.
- Building blocks read `participant_id = globals().get('participant_id')` so a pasted participant id block (`building_block_participant_id.ipynb`) wires itself up.
- Edit notebooks with the notebook tool, not by rewriting JSON. The tool stores a cell's source as one string; an `nbformat.read` and `nbformat.write` round trip afterwards restores the committed layout (one line per string), so the diff stays readable.
- Demo WAVs are regenerated by running the generator script from inside its own folder.

## Things that surprise

- The scheduler shuffles positions (`rng.permutation(n)`), not the ids: a NumPy array of `[2, anchor]` would turn the `2` into text. A scheduler screen's `test` is always a plain list with the ids of the YAML, and the order for a given seed is the same as when the ids were shuffled directly.
- `Staircase` levels run hardest to easiest; a step "down" lowers the index and is harder. The constructor rejects a negative `start_index`; `Staircase.from_config` counts a negative one from the end, so `-1` is the easiest level.
- `rt` is seconds from screen shown to submit, except N-AFC with `autoplay`, where it starts when the run-through ends: when it has finished, or at the click or key that interrupts it.
- `run_staircase` saves the `rt` of the N-AFC window: a staircase's `run_trial` returns a bool or `(correct, rt)`, and `run` hands `rt` to `update(correct, rt=None)`.
  Without an `rt` (a custom `run_trial` that returns a bool, a manual loop) the staircase's own timer counts from the last `next_screen()`, or, in a loop without `build_screen`, from the previous `update()` (the construction for the first trial).
- `whispy_dev.py` and `examples/results/` are git-ignored scratch space.

## Conventions

- The per-test names match: `<test>_screens(cfg)` builds, `run_<test>(...)` runs, `<test>_summary(results)` summarizes. Keep that pattern for a new test.
- Private helpers and widgets are `_named`; public entry points are exported from `whispy/__init__.py`, `whispy/ui/__init__.py`, `whispy/interfaces/__init__.py` and `whispy/utils/__init__.py`. Keep those lists complete.
- NumPy-style docstrings on public classes and functions, `from __future__ import annotations`, type hints, font family `"Helvetica"`.
- Extend what exists (a `StimuliHandler` subclass, a question widget type in `questionnaire.py`, a config key) before adding a new code path. A new test UI follows `NAFC`: `_resolve_config()`, `_build_ui()`, the key filter, an `_end_trial()` override, `get_results()`.
- When behaviour changes, update what describes it: the config comments, `docs/USER_MANUAL.md`, `README.md`, and the README's pictures.
  The pictures are generated by scripts in `.github/image_sources/`, which exists only on the author's machine (listed in `.git/info/exclude`; never commit it). Where the folder is missing, say that the pictures need an update.
  Change the script and run it again (in the `whispy` environment), never the picture: `diagrams.py` writes `architecture.svg` and `session.svg`, `screenshots.py` builds the real windows offscreen and writes `screen-*.png`, `plots.py` writes `plot-*.png`.
  Run `screenshots.py` again after a change to how a window looks.
  The session diagram and the plots exist twice, light and `-dark`; the README picks one by GitHub's theme with `<picture>`, so a new one needs both.

<!-- agent-workflow:start -->
## Agent workflow

This repository uses the `agent-workflow` plugin: one central backlog, agents that add to it, agents that work it, a verify gate before any agent talks to a person, and a person who reviews and merges.
The project's own settings are `.claude/workflow.md` (read it before planning work) and `.claude/workflow.json`.

- **Verify**: run `workflow-verify` from the repo or worktree root before you touch anything, and after each stage. A hook refuses to end a turn once (a session's and a subagent's alike), after a watched file changed, until verify has passed since; if you stop on purpose, or the edits are not yours, say so and stop again.
- **Backlog**: `.claude/backlog/backlog.md` is the to-do list, and the `agent-workflow:backlog` skill says how it works. Load the skill before proposing what to work on next. A defect found outside your task is added there (its number from `workflow-next-item`), not fixed on the side.
- **Rules**: `.claude/rules/<topic>.md` holds the lessons per subsystem and loads itself when you open a matching file. When a mistake is corrected, add one short bullet to the matching file.
- **Branches**: one task per branch off the main branch; a person reviews and says when to merge. Never commit to the main branch directly, and never merge the branch you are on into itself (a hook refuses that).
- **Unattended runs**: `/loop /agent-workflow:bughunt 4h` fills the backlog, `/loop /agent-workflow:overnight 8h` works it, `/agent-workflow:overnight report` is the morning review. `/agent-workflow:literature <topic>` turns papers into ranked ideas (`.claude/ideas/`).
<!-- agent-workflow:end -->
