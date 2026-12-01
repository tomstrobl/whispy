# Agent workflow for this project

This file is the project-specific half of the workflow skills (`backlog`, `ideas`, `literature`, `overnight`, `bughunt`).
The skills are generic; everything they need to know about this project is here or in `workflow.json` beside this file.
`/agent-workflow:workflow-setup` fills both in; after that, keep this file short and true.
Every section below is read by unattended agents that cannot ask a question, so write each one as an instruction.

## The project

`whispy` is a config-driven Python toolkit for listening tests: PyQt6 windows present MUSHRA, N-AFC staircase, ABX, scale and questionnaire screens, `sounddevice`/`pyfar` or OSC play the stimuli, YAML files in `configs/` describe each experiment, and notebooks in `examples/` run them.
Its users are researchers who edit YAML and press "Run All", and participants who sit in front of a fullscreen window.
Correct means: the results CSV holds exactly what the participant did, a session never traps or loses a participant's data, and a bad config fails at load time, before anyone is seated.
Read `CLAUDE.md` first: it holds the screen dict contracts, the Qt patterns that must hold and the conventions.

## Ranking rule

How the backlog is ordered, top first.

1. A broken `verify` on the main branch.
2. Wrong or lost results data: a CSV, rating, answer, response time or staircase track that does not match what happened.
3. Anything that stops or traps a participant mid-experiment: a crash, a window that cannot be left, a gate that cannot be passed, audio that keeps playing.
4. What a researcher meets when editing YAML or running the notebooks: a config key that is ignored or misread, an unclear load-time error, a broken example.
5. A defect only a developer or a test can meet.
6. Features, each as a new config key with a safe default.
7. Cleanups and speed-ups, only with a stated budget the code is currently missing.

## Verify

The command is `verify.command` in `workflow.json`.
Always run it through the wrapper, from the repo or worktree root: `workflow-verify`.
The wrapper writes the full log to `.claude/state/verify.log`, prints only its tail, and records a pass for the Stop hook.
A run takes about 10 seconds and needs no display and no sound device (`tests/conftest.py` sets the offscreen Qt platform).
It is `pytest` in the `whispy-dev` conda environment; the base Anaconda Python cannot load PyQt6 on this machine, so never run the tests with a bare `python`.
There is no linter, formatter or type checker.
The UI tests read the real files in `configs/`, so a config change can fail a test.

## Worktree setup

Nothing to do.
The `whispy-dev` environment already has every dependency, and `python -m pytest` run from a worktree's root imports that worktree's `whispy/` because the working directory comes first on the import path.
Do not run `pip install -e .` in a worktree: it would point the shared environment at that worktree.
Only after a change to the dependencies in `pyproject.toml`, install the new packages into `whispy-dev` by name and say so in the handover.

## Human checks

What an agent here cannot judge alone, so a branch that changes it ends as `needs-check` and not `ready`.

- Anything visible: how a window looks, how a layout scales with window size or monitor, fonts, colours, drag-and-drop feel.
- Anything audible: playback, looping, stopping, levels, a real sound device.
- OSC output to external audio software.
- A notebook run end to end, since the tests do not execute notebooks.

A handover for such a change says what to look at, where, what it should look like, what was measured, and what could not be verified.

## Exclusive resources

None.
The tests use no sound device, no port and no display.

## Bug hunt beats

One hunter takes one beat.
The paths are where it starts reading, not a fence; the rule file is the one it reads first (`.claude/rules/<file>`, or "none").

| Beat | What it covers | Rule file |
|---|---|---|
| `scheduler` | `whispy/experiment_scheduler.py`: the `experiment:` block to randomized screen dicts, block and section changes, progress, splitting above `max_conditions_per_gui` | none |
| `staircase` | `whispy/staircase.py`: the adaptive up/down rule, reversals, stopping, `run()` and its result rows | none |
| `audio` | `whispy/interfaces/`: `SoundDevice`, `OSCHandler`, `build_stimuli_handler()`, WAV loading and its load-time checks | none |
| `ui-shell` | `whispy/ui/base.py`, `experiment_host.py`, `info_window.py`: the one `QApplication`, blocking loop, close guard, host sharing, monitor selection | `ui.md` |
| `ui-trials` | `whispy/ui/n_afc.py`, `abx.py`, `scale_testing.py`, `drag_and_drop_mushra.py`: gates before submit, key filters, playback stop, `get_results()` shapes | `ui.md` |
| `questionnaire` | `whispy/ui/questionnaire.py`, `participant_id.py`: question types, visibility rules, required answers, the participant id | `ui.md` |
| `results` | `whispy/utils/results.py`, `plotting.py`: saving without overwriting, the autosaver, file names, plots and their statistics | `results.md` |
| `io` | everything read from outside: `configs/*.yml` through `read_config` and `load_design`, WAV files, CSVs given to plots; missing, mistyped and malformed input | `configs.md` |
| `tests` | `tests/`: a check that cannot fail, a stub that hides a defect, behaviour in `CLAUDE.md` that no test covers | none |

## Never

Project-specific things no unattended agent may do, in addition to the skills' own lists.

- Change a file marked as generated, or a `CHANGELOG.md`.
- Push to, or open a pull request against, `upstream` (`f-brinkmann/whispy`). Work stays on `origin`.
- Let anything agent-related into a branch meant for upstream: `CLAUDE.md`, `.claude/`, `.claude/` lines in `.gitignore`, or a commit message that mentions them.
- Rewrite a notebook's JSON by hand or commit a notebook with outputs; edit notebooks with the notebook tool.
- Regenerate or replace the demo WAVs in `examples/demo_stimuli/`, or touch `examples/results/` and `whispy_dev.py`, which are the author's scratch space.
- Remove the questionnaires' own `question_fontsize` and `question_spacing` overrides.
- Make a new behaviour something the user must change in Python: it is a new config key with a safe default and an inline comment.
- Bump the version in `pyproject.toml` or cut a release.
