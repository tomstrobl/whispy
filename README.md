<h1 align="center">whispy</h1>

<p align="center">
  <b>Listening tests from a YAML file</b><br>
  MUSHRA · Staircase N-AFC · ABX · Rating scales · Questionnaires
</p>

<p align="center">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-3776ab?logo=python&logoColor=white">
  <img alt="macOS, Windows, Linux" src="https://img.shields.io/badge/macOS%20%C2%B7%20Windows%20%C2%B7%20Linux-333">
  <img alt="MIT licence" src="https://img.shields.io/badge/licence-MIT-2ea44f">
</p>

## The tests

<table>
  <tr>
    <td align="center"><b>MUSHRA, drag and drop</b></td>
    <td align="center"><b>Staircase N-AFC</b></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/screen-mushra.png" alt="The MUSHRA screen: tiles dragged onto a rating scale."></td>
    <td width="50%"><img src="docs/images/screen-n-afc.png" alt="The N-AFC screen: three interval buttons, the second one is selected, and a Submit choice button."></td>
  </tr>
  <tr>
    <td align="center"><b>ABX</b></td>
    <td align="center"><b>Scale test</b></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/screen-abx.png" alt="The ABX screen: buttons to listen to A, B and X, and two answer buttons. A is selected."></td>
    <td width="50%"><img src="docs/images/screen-scale-test.png" alt="The scale test screen: a Play button, a five-point button scale from smooth to rough and a slider from dark to bright."></td>
  </tr>
</table>

<table align="center">
  <tr>
    <th width="150" align="left">Test</th>
    <th width="335" align="left">The question it answers</th>
    <th width="335" align="left">What the participant does</th>
  </tr>
  <tr><td><b>MUSHRA</b></td><td>How do stimuli compare to a reference?</td><td>Drags each stimulus onto a rating scale.</td></tr>
  <tr><td><b>Staircase&nbsp;N-AFC</b></td><td>Where is the threshold?</td><td>Picks the odd one out of N intervals.</td></tr>
  <tr><td><b>ABX</b></td><td>Can a difference be heard at all?</td><td>Says if X is the same as A or as B.</td></tr>
  <tr><td><b>Scale test</b></td><td>How rough or bright is a sound?</td><td>Rates one stimulus on several scales.</td></tr>
</table>

## One file describes one experiment

Each test has one self-contained config in [`configs/`](configs/).
Every key in it has a comment that says what it does.
These are the first two questions of [`configs/scale_testing.yml`](configs/scale_testing.yml), which give the scale test screen above.
The comments are a short form of those in the file.

```yaml
questions:
  - id: roughness                                 # the name of the question in the results
    prompt: "How **rough** does the sound feel?"  # the text above the scale (Markdown)
    scale_type: likert                            # a label for the results, nothing more
    interaction_method: buttons                   # buttons, slider or bipolar_slider
    scale_range: [1, 5]                           # one button for each whole number
    labels: ["smooth", "rough"]                   # the words at the two ends of the scale
  - id: brightness
    prompt: "How **bright** is the sound?"
    scale_type: continuous
    interaction_method: slider                    # a slider in place of the buttons
    scale_range: [0, 100]                         # the two ends of the slider
    labels: ["dark", "bright"]
```

The [User Manual](docs/USER_MANUAL.md) says which key changes what.

## The participant id and the questionnaires

Before the test, a window of its own can be configured that asks the participant for an anonymous id.
The id goes into the name of every results file, so the results carry no name (anonymised data).
Its questions and the rules for the answers are in [`configs/participant_id.yml`](configs/participant_id.yml).

Questionnaires are configured in YAML like everything else.
A general socio-demographic questionnaire and a consent form are included in [`configs/questionnaires/`](configs/questionnaires/).

## What an experiment looks like

This is how a full experiment notebook runs, from the first cell to the last.
It is one possible experiment: the setup, then welcome, a questionnaire, one listening test and thank-you, then the results.
You can put the stages together in a different way, for example with more tests or more questionnaires.

<p align="center">
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/session-dark.svg"><img src="docs/images/session.svg" alt="How a full experiment notebook runs, in three parts. Part 1, before the first window opens: read the config, check the sound files and the questions, load the sound, build the trials. An error stops the notebook. Part 2, the visible windows, as an example: welcome, questionnaire, the listening test and thank-you, then the last window closes. The listening test saves to the results file after every trial. Part 3, back in the notebook: a summary and plots from the results file. Part 3 could be skipped if you send the notebook file directly to participants." width="100%"></picture>
</p>

Each test comes as two notebooks in [`examples/`](examples/):

- **`building_block_<test>.ipynb`** is the test alone: read the config, run, save. Use it to try a config, or copy its cells into your own notebook.
- **`full_experiment_<test>.ipynb`** is the session in the picture, for a real participant.

A full experiment can be left alone with a participant:

- **A bad setup stops early.** A faulty config or sound file stops the notebook before a window opens.
- **No screen is skipped.** Submit is refused until everything was heard and answered.
- **The window cannot be closed by accident.**
- **The results are saved after every trial.**
- **The participant stays anonymous.** The id appears only in the file name.

## From answers to plots

The results are plain CSV files in `examples/results/`, one per session.
Use them for your own statistics; for a quick look, whispy has plot functions and summary tables.

<table>
  <tr>
    <td align="center"><code>plot_staircase()</code><br><sub>the track, its reversals, the threshold</sub></td>
    <td align="center"><code>plot_abx_accuracy_by_section()</code><br><sub>accuracy against chance</sub></td>
    <td align="center"><code>plot_mushra_mean_ratings()</code><br><sub>each rating and the means</sub></td>
  </tr>
  <tr>
    <td width="33%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/plot-staircase-dark.png"><img src="docs/images/plot-staircase.png" alt="A staircase plot: the level falls over the first trials, then moves up and down between levels 6 and 8. The reversals are marked and a dashed line shows the estimated threshold of 7.5."></picture></td>
    <td width="33%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/plot-abx-dark.png"><img src="docs/images/plot-abx.png" alt="An ABX accuracy plot: one bar near 0.93 for the easy pair and one near 0.53 for the hard pair, each with a confidence interval, and a dotted line at the chance level of 0.5."></picture></td>
    <td width="33%"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/plot-mushra-dark.png"><img src="docs/images/plot-mushra.png" alt="A MUSHRA plot: the single ratings and the mean rating of two test stimuli, one line for each of the two attributes."></picture></td>
  </tr>
</table>

## Quick start

whispy needs Python 3.11 or newer.

```bash
git clone https://github.com/f-brinkmann/whispy.git
cd whispy
pip install -e .
```

Then open [`examples/full_experiment_abx.ipynb`](examples/full_experiment_abx.ipynb) in VS Code or JupyterLab and click **Run All**.
The demo sounds are included, so the test runs as it is.

**New to whispy, or to Python?**
The [User Manual](docs/USER_MANUAL.md) goes step by step through the installation, the demos, your own sound files, a real experiment and the common problems.

## Development

```bash
pip install -e .
pytest -q
```

The tests need no display and no sound device: Qt draws offscreen and the playback is replaced by a stub.

The pictures of this page are made by three scripts in [`docs/images/`](docs/images/), so they can be made again after a change:
`screenshots.py` builds the real windows from the real configs, `plots.py` draws the result plots, and `diagrams.py` writes the two diagrams.

## Authors

Tom Strobl<sup>1</sup>, Maximilian Will<sup>1</sup>, Aron Manuel Ventura<sup>1</sup>, Felix Hochbaum<sup>2</sup>, Fabian Brinkmann<sup>1</sup> and Ennes Sarradj<sup>2</sup>

<sup>1</sup> Audio Communication Group, Technische Universität Berlin<br>
<sup>2</sup> Engineering Acoustics, Technische Universität Berlin

## Licence

MIT, see [`LICENSE`](LICENSE).
