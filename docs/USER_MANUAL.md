# whispy - User Manual

*A step-by-step guide for running listening tests with whispy. No prior
experience with the codebase is required, and only minimal Python knowledge
(running cells in a Jupyter notebook) is assumed.*

---

## Table of contents

1. [What is whispy?](#1-what-is-whispy)
2. [What you need](#2-what-you-need)
3. [Installation](#3-installation)
4. [Your first test in 5 minutes](#4-your-first-test-in-5-minutes)
5. [How whispy is organized](#5-how-whispy-is-organized)
6. [The one idea you must understand: config files](#6-the-one-idea-you-must-understand-config-files)
7. [The available tests](#7-the-available-tests)
8. [Using your own audio files](#8-using-your-own-audio-files)
9. [Running a real experiment with participants](#9-running-a-real-experiment-with-participants)
10. [Where your results end up](#10-where-your-results-end-up)
11. [Changing the look and the wording](#11-changing-the-look-and-the-wording)
12. [Troubleshooting](#12-troubleshooting)
13. [Glossary](#13-glossary)

---

## 1. What is whispy?

whispy is a Python toolkit for **listening tests** (also called perceptual
experiments): you play sounds to a participant, they answer questions about
what they heard, and their answers are saved to a table you can analyze later.

The key design decision: **you describe your experiment in a text file (a
YAML config), not in Python code.** The Python side is already written for
you - ready-made Jupyter notebooks in the `examples/` folder run each kind of
test. To make your own experiment you typically only:

1. put your audio files (WAVs) in a folder,
2. edit one config file (which sounds, how many trials, what the question says),
3. press "Run All" in the matching notebook.

## 2. What you need

- **A computer with audio output** (Windows, macOS, or Linux) and good
  headphones/loudspeakers for the actual test.
- **Python 3.11 or newer.** The easiest way to get it is
  [Anaconda](https://www.anaconda.com/download) (recommended if you're new to
  Python) or [python.org](https://www.python.org/downloads/).
- **Git** to download the repository ([git-scm.com](https://git-scm.com/downloads)).
- **A program that opens Jupyter notebooks.** We recommend
  [Visual Studio Code](https://code.visualstudio.com/) with the *Python* and
  *Jupyter* extensions (already tested with whispy). PyCharm or the classic
  `jupyter lab` in the browser also work (install the latter with
  `pip install jupyterlab`; whispy does not bring it).
- **Your stimuli as WAV files** - only needed for your own experiment; the
  demos ship with generated example sounds.

## 3. Installation

Open a terminal (on Windows: "Anaconda Prompt" if you use Anaconda, otherwise
PowerShell) and run the following commands one by one.

**Step 1 - get the code.** `cd` into the folder where you want whispy to
live, then:

```bash
git clone https://github.com/f-brinkmann/whispy.git
cd whispy
```

**Step 2 (recommended) - create a separate Python environment**, so whispy's
packages don't interfere with anything else on your machine. With Anaconda:

```bash
conda create -n whispy python=3.12
conda activate whispy
```

(Every time you come back later, run `conda activate whispy` again first.)

**Step 3 - install whispy and everything it needs:**

```bash
pip install -e .
```

This single command pulls in all required packages (PyQt6 for the windows,
sounddevice/pyfar for audio, pandas for results, Jupyter support, …). The
`-e` means "editable": if you later pull an update of the repository with
`git pull`, you normally don't need to reinstall. If a notebook then reports a
missing module, run `pip install -e .` again.

On Linux, the sound library PortAudio is not included: install it with your package manager (Debian/Ubuntu: `sudo apt install libportaudio2`).

**Step 4 - check it works.** Open the whispy folder in VS Code, open
`examples/building_block_abx.ipynb`, and when asked to pick a *kernel* /
*Python environment*, choose the `whispy` environment you just created. Then
read on.

## 4. Your first test in 5 minutes

1. In VS Code, open **`examples/building_block_abx.ipynb`**.
2. Click **Run All** (or run the cells top to bottom with `Shift+Enter`).
3. A window opens: this is the ABX test.
   Play the three sounds A, B and X (each at least once), then choose whether X is the same as A or B, and submit.
   Use the on-screen buttons or the keyboard (keys `A`/`B`/`X` to listen, `←`/`→` to choose, `Enter` to submit).
4. Complete the 16 demo trials (2 pairs, 8 times each).
   For a shorter first try, set `repetitions: 2` in `configs/abx.yml`, which gives 4 trials.
   The window closes by itself after the last one.

   > **Note:** the test windows deliberately **cannot be closed with the ✕
   > button** - a participant must finish the screen first.
   > To abort, press the **interrupt (stop) button** of the notebook: the cell stops and the window closes (see [Troubleshooting](#12-troubleshooting)).
5. The notebook then goes on by itself: it shows the percent correct, saves your answers as a CSV file in `examples/results/`, and draws the plots.
   If you run the cells one by one, run these cells too: nothing is saved before the save cell.

That's the entire workflow. Every other test works the same way, just with a
different notebook and config file.

## 5. How whispy is organized

```
whispy/
├── configs/            ← the files YOU edit to design an experiment
│   ├── abx.yml                    (one self-contained experiment each)
│   ├── drag_and_drop_mushra.yml
│   ├── staircase_n_afc.yml
│   ├── scale_testing.yml
│   ├── design.yml                 (shared look: colors, fonts, window size)
│   ├── welcome.yml / thanks.yml   (the framing screens' text)
│   ├── participant_id.yml         (the questions for the anonymous participant ID)
│   └── questionnaires/            (consent + survey questions)
├── examples/           ← the notebooks YOU run
│   ├── building_block_<test>.ipynb   (minimal: just the test + saving)
│   ├── full_experiment_<test>.ipynb  (setup check → welcome → participant ID → consent → test → thank-you)
│   ├── demo_stimuli/                 (example WAVs for each demo)
│   └── results/                      (created by the first save: your CSV files, and the plots in plots/)
└── whispy/             ← the Python package itself (you normally never touch it)
```

Each test exists in two notebook flavors:

- **`building_block_<test>.ipynb`** - the minimal version: load the config,
  run the test, save results. Use this to try things out, and as the
  copy-paste source when assembling your own notebook.
- **`full_experiment_<test>.ipynb`** - the version you run with a real
  participant: a check of the config and the stimuli with no window open →
  welcome screen → participant ID window (which creates an anonymous
  participant ID) → consent questionnaire → the test → thank-you screen.

For a visual overview of how these pieces fit together (notebooks → configs →
scheduler → UI windows → audio → results), see the architecture diagram
[`.github/images/architecture.svg`](../.github/images/architecture.svg), which you can also
put on a slide.

## 6. The one idea you must understand: config files

Everything about an experiment lives in one YAML file in `configs/`. YAML is
just structured text - three rules cover almost everything you'll see:

```yaml
key: value            # a setting
parent:               # a group of settings - note the indentation below
  child: 123          #   indentation is 2 spaces and it MATTERS
my_list:              # a list
  - first item
  - second item
```

Use spaces (never tabs), keep the indentation exactly as in the existing
files, and put text containing special characters in quotes (`"like: this"`).
A text needs quotes if it contains `: ` or ` #`, or starts with a character such as `*`, `%`, `@`, `[` or `{` - for example `task: "**Which** sound is louder?"`.
Be careful with ` #`: without quotes, everything after it is cut off and there is no error.
A key that whispy does not know, for example a misspelled one, stops the notebook in its setup cell, with an error that suggests the right key (section 9).

Every config in `configs/` has **inline comments explaining each setting** -
open one and read along.

Each experiment config (e.g. `configs/abx.yml`) is *self-contained*: it holds
the stimulus list, the test behavior, the on-screen wording, and the trial
plan for that one experiment. Only the shared visual theme lives elsewhere,
in `configs/design.yml` (section 11).

**Golden rule: to change your experiment, edit the YAML - the only Python you
normally change is the path to your sounds in the setup cell (section 8).**

## 7. The available tests

| Test | What it measures | Notebook(s) | Config |
|---|---|---|---|
| **ABX** | Can two sounds be told apart at all? Participant hears A, B, and X (a copy of A or B) and says which one X matches. Chance level is 50 %. | `building_block_abx.ipynb`, `full_experiment_abx.ipynb` | `configs/abx.yml` |
| **MUSHRA (drag & drop)** | How do several versions of a sound *rate* against a reference (e.g. audio quality)? Participant drags one tile per stimulus onto a rating scale; Continue works only once the reference and every tile have been heard and every tile has been dragged (or double-clicked, which sets the neutral value). | `building_block_drag_and_drop_mushra.ipynb`, `full_experiment_drag_and_drop_mushra.ipynb` | `configs/drag_and_drop_mushra.yml` |
| **Staircase N-AFC** | What is the *threshold* of hearing a difference? An adaptive procedure makes trials harder after correct answers (in the demo: two in a row) and easier after a mistake; each trial is an N-alternative forced choice ("which of these N sounds is the odd one out?"). | `building_block_staircase_n_afc.ipynb`, `full_experiment_staircase_n_afc.ipynb` | `configs/staircase_n_afc.yml` |
| **Scale testing** | How does a single sound score on one or more rating scales (Likert buttons or sliders)? One stimulus per screen, several questions stacked below it. | `building_block_scale_testing.ipynb`, `full_experiment_scale_testing.ipynb` | `configs/scale_testing.yml` |

**Keyboard control:**

| Test | Keys |
|---|---|
| ABX | `A` `B` `X` (or `1` `2` `3`) play, `←` `→` choose, `Enter` submits |
| MUSHRA | `R` plays the reference; the tiles need the mouse |
| Staircase N-AFC | `1`-`9` play and choose an interval (the last one played is the answer), `Enter` submits |
| Scale testing | `Space` or `P` plays, `Enter` submits; the ratings need the mouse |

If a screen is not complete, Submit opens a small window that says what is missing.
`Enter` or its Continue button closes this window, and the other keys of the test keep working while it is open.

**Good to know when you plan a test:**

- **Random order.** MUSHRA and scale testing use a new random order in every run.
  ABX has `seed: 0` in `configs/abx.yml`, so **every participant gets the same trial order and the same X**; set `seed: null` for a new order in every run.
- **MUSHRA: hidden reference and anchor.** whispy does not add them for you.
  Put the id of the reference, and the id of your anchor, into the section's `test:` list.
  A section with more than 7 test sounds is split over several screens.
- **Staircase: levels.** List `levels:` from hardest to easiest, without the `standard` sound.
  The run stops at `max_reversals` or at `max_trials`, whichever comes first, so "Trial X of Y" can end before Y.
  The notebook also makes a dry run with a simulated listener before the real one.
- **Scale testing: questions.** `questions:` is shown for every sound.
  To ask other questions for some sounds, add `per_stimulus_questions:` (there is an example in `configs/scale_testing.yml`) and keep `questions:` for the rest.
  A slider moves in whole numbers, so use a range such as `[0, 100]`, not `[0, 1]`.

Three more building blocks provide the framing around a test:

- `building_block_welcome_and_thanks.ipynb` - the welcome screen shown before
  everything and the thank-you screen shown at the end
  (`configs/welcome.yml`, `configs/thanks.yml`).
- `building_block_participant_id.ipynb` - the window in which the
  participant makes the anonymous participant ID
  (`configs/participant_id.yml`, section 9).
- `building_block_questionnaire.ipynb` - runs any questionnaire config
  (demo: the general pre-experiment survey), for example the consent
  questionnaire (`configs/questionnaires/questionnaire_consent.yml`).

**To build your own custom experiment**, create a new notebook **in the `examples/` folder** and paste the building blocks one after the other (welcome → participant ID → consent → one or more tests → thanks).
Keep the cells of each block together and in their order, because the blocks use the same variable names; they bring their own imports.
Each block checks its own config only when its cell runs, so add one check of all configs as the first cell (section 9).
Put the participant ID block before everything that saves a file, or the file names have no ID.
For the consent form, change `config_path` in the questionnaire block to `questionnaire_consent.yml`.

The full-experiment notebooks have the same steps, but they also check the setup first, keep one window open for the whole session, and save after every trial.
For real participants, start from a copy of one of them.

## 8. Using your own audio files

The demo sounds in `examples/demo_stimuli/` are synthetic examples. For a
real experiment you swap in your own WAVs and change one line in the notebook:

**Step 1.** Put your WAV files into one folder (anywhere on your computer).

**Step 2.** In the notebook's setup cell, point `stimuli_dir` at that folder:

```python
stimuli_dir = Path(r"C:\my_experiment\stimuli")            # Windows
# stimuli_dir = Path("/Users/me/my_experiment/stimuli")    # macOS, Linux
```

**Step 3.** In the experiment's config, map a short **stimulus id** to each
file under the `SoundDevice:` block, then use those ids in the trial plan.
For ABX, for example:

```yaml
SoundDevice:
  ref:  { file: reference.wav }
  proc: { file: processed.wav }

pairs:
  - { a: ref, b: proc, name: my comparison }
```

Replace the demo entries, do not add to them: every file listed there must be in your folder, also if no trial uses it.

The ids (`ref`, `proc`, …) are what gets written into the results file, so
choose descriptive names that start with a letter.
Numbers work too, also mixed with names in one section.

**Rules your files must follow** (whispy checks them when loading and stops
with a clear error that lists every violation):

- **WAV format.** Mono and stereo are both fine, but a file must not have more
  channels than your sound device can play.
  The pre-flight check below asks the current output device about the channels and the sampling rate of your files.
- **Not empty** - every file must hold at least one sample.
- **Complete files** - a file cut off during a copy (it holds fewer samples
  than its header declares) is refused; copy it again.
- **No clipping** - every sample must stay below full scale
  (|amplitude| < 1). Normalize with some headroom, e.g. to a peak of ~0.7.
  A peak close to 1.000 in the report can mean that the file was already
  clipped when it was exported.
- **One sampling rate for all files** - you can't mix 44.1 kHz and 48 kHz in
  one experiment.
- **Every id used in the trial plan must be defined** under `SoundDevice:`.
- **No empty ids** - a pair's `a:` or `b:`, the staircase's `standard:`, or an
  entry of a `test:` or `levels:` list left without a value would play
  nothing, so the participant would hear a silent interval. Only a section's
  `reference:` may be empty (it means "no reference").

The setup cell of every test notebook runs a **pre-flight check** of the sounds.
It is a part of `whispy.check_experiment` (section 9); to run it alone, call `whispy.utils.check_stimuli(config_path, stimuli_dir, strict=True)`.
It lists every file with its sampling rate, duration and peak level, flags problems, and
stops the notebook before anything is played if the stimulus set is not ready.
It also shows the name of the output device, and stops if there is no output device or if the device cannot play one of the files.
Run the setup cell after any change to your stimuli, *before* seating a
participant.

**Using external audio software instead:** with `output: osc` whispy plays nothing itself, but sends one OSC message per stimulus to the `ip` and `port` under `OSCHandler:`.
There are then no files and no output device to check; the pre-flight check tests that every id
used in the trial plan has an entry with an `address` under
`OSCHandler.stimuli:`, that every `address` (and `stop_address`) starts with
`/`, and that `args` and `stop_args` are a list such as `[1, left]` or one
value, which is sent as one argument (`args: left` sends `left`, not its
letters).
`OSCHandler` applies the same rules when it is built.

## 9. Running a real experiment with participants

Use the `full_experiment_<test>.ipynb` notebook.
It first **checks the setup** with no window open.
If something is wrong, the notebook stops there with an error, before the participant sees anything.

**What is checked.**
The setup cell calls `whispy.check_experiment` with every config that the notebook reads: the test, the welcome and thank-you texts, the participant ID window and the consent questionnaire, and also `configs/design.yml`.
One error lists all mistakes of all files, each with the file, the block, the key, the wrong value and what is allowed.
The check finds:

- a **misspelled or unknown key**, with a suggestion: `` `experiment: repetition` is not a key that whispy knows (did you mean `repetitions`?) ``,
- a **wrong value**: a word in place of a number, a color that does not exist, `"false"` in quotes, an unknown `interaction_method:`, a `scale_range:` that is not whole numbers,
- a **missing or empty setting** that a window needs, such as `trial: task:`,
- a **name that is not defined**: a MUSHRA `attribute:`, a stimulus id, a question under `depends_on:`,
- every problem of the **sound files** (section 8).

**What the check cannot find.**
It cannot know what you meant: a wrong but valid value, such as the wrong sound file, is accepted.
A color without quotes (`fontcolor: #ff0000`) is an empty value for YAML; in a `ui:` block it is ignored, and a text that is cut off at ` #` is accepted.
The check does not look at the layout, for example a text that is too long for the screen, and it does not test whether the monitor in `screen:` is connected.
So run the complete notebook once yourself, with sound, after every change and before the first participant.

**In your own notebook** the same rule applies: check every config in the first cell, before the first window opens.
Give the call the configs that your notebook uses:

```python
import whispy
whispy.check_experiment(
    'abx', '../configs/abx.yml', 'demo_stimuli/abx',   # or 'mushra', 'scale_test', 'staircase'
    info_screens=['../configs/welcome.yml', '../configs/thanks.yml'],
    participant_id='../configs/participant_id.yml',
    questionnaires=['../configs/questionnaires/questionnaire_consent.yml'])
```

For a notebook with several tests, make one call for each test.

Then the notebook runs, in order:

1. **Welcome screen** - a fullscreen greeting; edit the text in
   `configs/welcome.yml` (markdown formatting works; a long line wraps at
   `info_max_text_width` in `configs/design.yml`, about 90 characters, and
   a wrapped line has the same line spacing as a line you break by hand).
2. **Participant ID window** - builds an **anonymous participant ID** from
   four short answers (the first letters of the parents' names, the last
   letter of the participant's own name and a birthday digit → `HPo1`). Each
   answer must be exactly one character: a letter for the names, a digit for
   the birthday; a wrong answer shows a hint and the window stays open. The
   ID is kept in memory for the rest of the notebook and is baked into the
   *names* of all files saved for this participant, so the results of the
   test carry no name. Letters such as Ö or é stay in the file name
   (`abx_ÖPo1_...csv`); a character that is no letter or digit, such as a
   space or a slash, becomes `_`.
   Upper and lower case count: `HPo1` and `hPo1` are two different IDs.
   Edit the questions and their rules in `configs/participant_id.yml`.
3. **Consent questionnaire** - records the participant's full name, the
   consent answers and, for test subject hours, the matriculation number; its
   answers go to a file of their own (`consent_<ID>_<timestamp>.csv`). This
   file holds the name together with the ID, so keep it apart from the results
   that you share. Edit the questionnaire in
   `configs/questionnaires/questionnaire_consent.yml`;
   `building_block_questionnaire.ipynb` explains the question types.

   > **Important: a "No" does not stop the experiment.** whispy only saves the
   > answer *No (abort the listening experiment)*, and the test starts anyway.
   > Ask the participant to call you in that case, then stop with the interrupt (stop) button of the notebook, and delete the files.

   The general survey (age, hearing, experience) is not part of the full
   experiments; `building_block_questionnaire.ipynb` shows it.
4. **The test itself** - every trial/screen swaps its content into the same
   window; each cell blocks until the participant finishes.
5. **Thank-you screen** - edit `configs/thanks.yml`.

All five steps share **one fullscreen window**: the welcome cell opens it
(`host = ExperimentHost()`) and the thank-you cell closes it, and every
screen in between is drawn inside it - so the participant never sees your
desktop, not even for a split second between two screens. If the test cell
fails, the window closes by itself. If another cell fails, close the window by
running `host.close()` in a new cell.
If you interrupt a cell that shows a screen (the stop button of the notebook), the window closes by itself in every cell; to go on, start again from the top of the notebook.
If you run the welcome cell again while the window is open, a new window opens and the earlier one closes by itself.

**Checklist per participant:**

- [ ] Restart the notebook kernel (fresh start, no leftover variables).
- [ ] Check audio output device (the setup cell prints its name) and a
      comfortable, fixed playback level, and listen to the sounds.
- [ ] Run the notebook top to bottom (or "Run All"); hand over the keyboard/mouse.
- [ ] After the thank-you screen, confirm the CSV files appeared in
      `examples/results/` with the participant's ID in the filename.
- [ ] Look for `WARNING: stimulus ... could not be played` below the test cell:
      the participant did not hear these sounds (section 12).

The test windows can't be closed by the participant until the current screen
is completed, so a stray click on ✕ won't lose data.
After the thank-you screen the window closes and the notebook shows the results and the plots, so take over the screen at that point.

## 10. Where your results end up

Every experiment writes a CSV file into **`examples/results/`**. Files are
**never overwritten** - a number is appended if the name already exists -
and every filename carries a timestamp:

- with a participant ID: `abx_HPo1_20260707_143000.csv`
- without one (building blocks run standalone): `abx_0001_20260707_143000.csv`,
  with the lowest number not yet used for that experiment in the folder

A full experiment writes two files: the consent answers and the test.

In the **full-experiment notebooks** the test's CSV is written
**incrementally**: the run cell rewrites the file after every completed trial
(MUSHRA and scale testing: after every screen), so if the notebook crashes, only
the current screen is lost. The "save" cell at the end then only reports the
file's path. If a run stops before the first answer, an empty file stays in the
folder; you can delete it. The building blocks call `save_results(...)` once at
the end instead, so nothing is on disk before that.

A CSV is a plain table: open it in Excel, or in Python with
`pandas.read_csv(...)`.
pandas turns ids that look like numbers into numbers (`01` becomes `1`); read such a file with `whispy.utils.Plotting().read_results(...)`, which keeps the ids as they are in the file.
In Excel, import it with *Data > From Text/CSV* and do not save over the original file.

| Test | One row per | Most important columns |
|---|---|---|
| ABX | trial | `section_name` (the pair), `a`, `b`, `x`, `selected`, `correct_bool`, `rt` |
| MUSHRA | rated sound | `block_name`, `section_name`, `attribute`, `reference`, `test` (the sound), `rating`, `rt` |
| Staircase | trial | `trial`, `level`, `correct`, `reversal`, `rt` |
| Scale testing | question | `block_name`, `section_name`, `stimulus`, `question`, `answer`, `rt` |

- `rt` is the time in seconds from the screen being shown to Submit or Continue, so it includes the listening.
  In MUSHRA and scale testing, all rows of one screen have the same value.
  In a staircase with `test.autoplay: true`, `rt` starts when the automatic run-through ends: after the last sound and its `autoplay_gap`, or at the moment the participant interrupts it with a click or a key.
- The participant ID is only in the file name, not in a column.
- **The staircase threshold is not in the file.**
  The notebook prints it and draws it in the plot.
  With numbers as levels, it is the mean `level` of the last reversals (`reversals_for_threshold`, 4 in the demo).

**Summaries and plots.** The notebooks show a summary table for ABX (percent correct with a 95 % confidence interval) and scale testing (mean answers), and plots for ABX, MUSHRA and the staircase.
The plots are saved in `examples/results/plots/`, without the participant ID in their names.
`whispy.abx_summary(...)`, `whispy.scale_test_summary(...)` and the functions of `whispy.utils.Plotting()` also take the path of a saved CSV, so you can use them later.
Stimuli are in numeric order if all their ids are numbers (1, 2, 10), otherwise in alphabetical order.

## 11. Changing the look and the wording

- **Wording:**
  - The task question is `trial: task:` (ABX, staircase, scale testing) or the `task:` of each scale under `attributes:` (MUSHRA).
  - The submit button, the hint below it and the progress text are under `ui:` (`submit_button_text`, `submit_hint`, `progress_text`).
    MUSHRA has only `progress_text` and `block_message` there, the text shown before each block.
  - The welcome, thank-you, participant ID and questionnaire texts are in their own files.
  - A few texts are fixed in English: *Continue* on the info screens and questionnaires, the MUSHRA buttons, and reminders such as "You have to listen to ...".
- **Look** (window size, colors, font sizes, button geometry) lives centrally in
  `configs/design.yml`, so all tests share one theme. A design key can be
  overridden for a single experiment by adding it to that experiment's `ui:`
  block - e.g. `configs/abx.yml` sets its own content area with
  `content_area_size: [75, 75]`.
  Exception: set `window_size` and `screen` in `design.yml` itself, because the shared window of a full experiment reads only that file.
- Useful `design.yml` keys: `window_size` (`"fullscreen"` or `[width,
  height]`), `screen` (which monitor windows open on: `"primary"`,
  `"cursor"`, or a monitor index/name - handy when the experimenter's screen
  differs from the participant's; a hint such as "listen to every sound
  first" opens on the monitor of the test window that shows it),
  `info_max_text_width` (where a long line on a welcome, thank-you or block
  message wraps, in characters; `null` wraps only at the screen edge; set it
  in `design.yml` itself, as the info screens do not read a test's `ui:`
  block), and the font sizes (`fontsize` for the info screens, a `*_fontsize`
  key for most other texts).
- The participant ID window and the questionnaires set their own `window_size`,
  and the questionnaires their own font sizes. Change these in their configs.
- In ABX, staircase and scale testing, the font sizes are for a window 600 px
  high and grow with it: a `6` is about 11 on a screen 1080 px high.
- Every test shows a **progress bar** ("Trial X of Y"; in MUSHRA "Screen X of
  Y"). Switch it off with
  `show_progress: false` in the test's `ui:` block; set the wording with
  `progress_text`.

## 12. Troubleshooting

**A test window is open and I can't close it.**
By design - participants must finish the screen first.
To stop, press the **interrupt (stop) button** of the notebook (VS Code: *Interrupt* at the top of the notebook, or the stop button beside the running cell).
The cell ends with a `KeyboardInterrupt`, the sound stops and the window closes, also the shared window of a full experiment.
The screens completed before are kept: in a full experiment they are in the results file; in a building block, save them as shown under `WindowClosedError` below.
If the window stays open, **restart** the notebook kernel.

For quick testing of a building block, add `debug=True` to the run call, e.g. `whispy.run_abx(screens, handler, config_path, debug=True)`.
The ✕ button then works, and the participant can submit without listening or answering, so never use it in a real session.
In a full experiment, also open the window with `ExperimentHost(debug=True)`.

In the full-experiment notebooks the shared window stays open between cells
on purpose; it is closed by the thank-you cell. If a cell ended with an error
and the window is still open, run `host.close()` in a new cell.

**`WindowClosedError` during a test.**
The window was closed before the participant submitted the current screen
(with `debug=True` the ✕ button works), or the test cell was run again after
the thank-you cell had closed the shared window. The run stops there and
never writes a row for a screen nobody answered.
In a full experiment, the results file holds the completed screens.
In a building block nothing is saved yet; if at least one screen was completed, save them in a new cell (for a staircase, use `staircase.get_results()` in place of `sys.last_value.partial_results`):

```python
import sys
from whispy.utils import save_results
save_results(sys.last_value.partial_results, 'abx')
```

To run the test again, **restart the kernel and run the whole notebook**.

**`RuntimeError: This staircase already has ... trial(s)`.**
The staircase test cell was run a second time.
A staircase remembers its answers, so whispy refuses to start a new run with it: the answers of two runs would mix.
In a building block, run the cell with `whispy.Staircase.from_config(...)` again, and then the test cell.
In a full experiment, **restart the kernel and run the whole notebook**, because the shared window is closed after the error.
Both ways discard the answers of the earlier run.
A full experiment has already saved them in the results file of that run; in a building block, save them first in a new cell:

```python
from whispy.utils import save_results
save_results(staircase.get_results(), 'staircase_n_afc')
```

In a full experiment, the refused run leaves an empty results file, which you can delete.

**`ValueError: The setup is not ready` in the setup cell.**
Read the message: below the name of each file it lists every mistake with its place and what is allowed.
Correct them, save the file and run the notebook again.
"... is not a key that whispy knows" means a misspelled key, a key in the wrong block, or a wrong indentation.
"... has no effect here" means that only another test or window reads this key: remove it.
If the message is about the stimuli, a rule from section 8 was broken (clipping, mixed sampling rates, a missing, empty, unreadable or cut-off file, an
empty id, or an id in the trial plan that isn't defined under `SoundDevice:`). The report printed
above the error by the pre-flight check lists every file and every problem.

**No sound, or sound on the wrong device.**
whispy plays through your system's *default* output device via the
`sounddevice` package. Set the right device as default in your operating
system's sound settings before starting, then restart the kernel.
The setup cell prints the name of the device, and stops with an error if there is no output device or if it cannot play the channels or the sampling rate of your files.

If a sound fails later, during the test, the participant sees **no error**: the test goes on in silence and the answers are saved.
You see a line like this one below the test cell:

```text
WARNING: stimulus 'ref' could not be played on screen 3, the participant heard nothing. PortAudioError: Invalid number of channels
```

It comes at the first failure of each sound and then only at the 10th, 100th, ... one, so more screens than the named one can be affected.
The results file does not mark these answers: write the screens down or repeat the session.
whispy cannot notice everything, for example a volume of zero or a headphone that is not plugged in, so always listen to the sounds on the real setup before a session.

**`ModuleNotFoundError: No module named 'whispy'` (or `PyQt6`, `pyfar`, …).**
The notebook is running in the wrong Python environment. In VS Code, click
the kernel picker (top right of the notebook) and select the environment
where you ran `pip install -e .` (e.g. `whispy`).

**I edited a config but nothing changed.**
Configs are read when the setup cell runs. Re-run the notebook from the
setup cell (or restart and Run All) after saving the YAML.

**YAML error when loading a config** (`ScannerError`/`ParserError`).
The message names the line. The usual causes are wrong indentation, a tab, or
a text that needs quotes (section 6). Compare your edit against the untouched
parts of the file, or against the version on GitHub.

**`ValueError: ... the key 'ui' is written twice in the same block`.**
A config file has the same key twice at the same level, for example two
`ui:` blocks. YAML would silently keep only the last one, so whispy stops
instead. The message names the file and both lines: remove one of them, or
move its keys into the other.

**Windows open on the wrong monitor.**
Set the `screen:` key in `configs/design.yml` (see section 11).
If whispy does not find that monitor, it uses the primary one without a message.

**The notebook cell seems stuck / never finishes.**
It's probably *waiting* - the test cells block until the window is
completed. Look for an open whispy window (possibly on another monitor or
behind other windows).

## 13. Glossary

- **Stimulus** - one sound (a WAV file) played to the participant, referred
  to by its short **stimulus id** from the config.
- **Trial** - one question answered by the participant (e.g. one A/B/X
  presentation).
- **Screen** - one window's worth of content; some tests put several stimuli
  on one screen (MUSHRA), others one trial per screen (ABX, N-AFC).
- **Block / section** - grouping levels for trials in the config; their
  names are written into the results so you can filter by them (not for the
  staircase).
- **Reference** - the known "original" sound that test stimuli are compared
  against (used by MUSHRA).
- **N-AFC** - *N-alternative forced choice*: the participant *must* pick one
  of N options (no "don't know").
- **Staircase** - an adaptive procedure that homes in on a perception
  threshold by making trials harder after correct answers and easier after
  wrong ones. A **reversal** is a trial where the direction changes; the
  threshold is the mean level of the last reversals.
- **MUSHRA** - *MUltiple Stimuli with Hidden Reference and Anchor*, a
  standard method for rating audio quality of several versions at once.
- **YAML** - the human-readable text format of the config files.
- **Kernel** - the Python process behind a Jupyter notebook; restarting it
  gives you a clean slate.
