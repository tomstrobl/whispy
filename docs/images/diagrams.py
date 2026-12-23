#!/usr/bin/env python3
"""Writes the diagrams of the README: session.svg and architecture.svg, each
also as a -dark.svg for GitHub's dark theme.

    python docs/images/diagrams.py

Change a diagram here and run this again, never in the .svg.
A picture file looks the same on every page that shows it, which a Mermaid
block does not: its look changes with the renderer of the day.
The light colours are those of ``configs/design.yml``, so the diagrams match
the screenshots. The arrow heads are drawn as shapes, not as SVG markers, since
not every renderer draws a marker.

``session.svg`` is a state diagram: a filled dot is the start, a ringed dot is
the end, a crossed circle is a stop after an error, a box is a state, and the
words at an arrow say what causes the step. Its layout was drawn by hand in
draw.io (the first page of ``diagrams.drawio``) and is repeated here, so that
it is an SVG with real text in both themes. ``architecture.svg`` is a data
flow: a box is a part of the repository, and the words at an arrow say what
goes from one part to the next.
"""
from __future__ import annotations

import math
import pathlib
from xml.sax.saxutils import escape

SANS = "-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,SF Mono,Menlo,Consolas,monospace"

# The colours of each theme. The light ones are those of design.yml.
THEMES = {
    "light": dict(
        PAPER="#f7f9fd",    # the picture's background
        WINDOW="#eef1f7",   # window_background_color of design.yml
        BAND="#fbf4e3",     # the config's row
        CARD="#ffffff",
        EDGE="#cfd6e6",
        INK="#2b2f38",      # fontcolor of design.yml
        SOFT="#566074",
        FAINT="#8590a6",
        LINE="#8590a6",
        INDIGO="#5168a6",   # button_color_initial of design.yml
        GREEN="#3c9a59",    # a darker button_color_active, readable as text
        AMBER="#b0781a",
        CORAL="#cf5f3f",
        TEAL="#1f8a8a",
        PURPLE="#7b5bb5",
    ),
    # for GitHub's dark theme: its page colours, and lighter accents
    "dark": dict(
        PAPER="#0d1117",
        WINDOW="#1b2233",
        BAND="#2a2313",
        CARD="#161b22",
        EDGE="#30363d",
        INK="#e6edf3",
        SOFT="#9da7b3",
        FAINT="#768390",
        LINE="#768390",
        INDIGO="#8ea4e6",
        GREEN="#56d364",
        AMBER="#e3b341",
        CORAL="#f0886a",
        TEAL="#39c5cf",
        PURPLE="#bc8cff",
    ),
}
SUFFIX = ""


def use(theme):
    """Make ``theme`` the colours of the pictures drawn after this call."""
    global SUFFIX
    globals().update(THEMES[theme])
    SUFFIX = "" if theme == "light" else f"-{theme}"


use("light")


class Picture:
    """One SVG picture, built from a few shapes."""

    def __init__(self, width, height, label):
        self.width, self.height = width, height
        self.out = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="{width}" height="{height}" role="img" aria-label="{escape(label)}">',
        ]

    def add(self, svg):
        self.out.append(svg)

    def text(self, x, y, words, size=12.5, fill=None, anchor="start", weight=400,
             family=SANS, spacing=None, raw=False):
        """A line of text. ``raw`` keeps ``words`` as SVG (for a tspan)."""
        fill = fill or SOFT
        extra = f' letter-spacing="{spacing}"' if spacing else ""
        body = words if raw else escape(words)
        self.add(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
                 f'font-weight="{weight}" font-family="{family}"{extra}>{body}</text>')

    def mono(self, x, y, words, fill=None, size=11.5, anchor="start"):
        self.text(x, y, words, size, fill or INDIGO, anchor, 500, MONO)

    def label(self, x, y, strong, rest=""):
        """A row's name: small capitals, and a quieter half after it."""
        tail = (f'<tspan fill="{FAINT}" font-weight="400" letter-spacing="0">  '
                f'{escape(rest)}</tspan>') if rest else ""
        self.text(x, y, escape(strong) + tail, 11, SOFT, "start", 700, spacing="0.08em", raw=True)

    def box(self, x, y, w, h, fill=None, stroke=None, radius=12, opacity=None, dashed=False):
        fill, stroke = fill or CARD, stroke or EDGE
        extra = f' stroke-opacity="{opacity}"' if opacity else ""
        extra += ' stroke-dasharray="5 4"' if dashed else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" '
                 f'stroke="{stroke}"{extra}/>')

    def card(self, x, y, w, h, colour):
        """A white card with its top edge in its colour."""
        self.box(x, y, w, h)
        self.add(f'<path d="M{x} {y + 12}a12 12 0 0 1 12 -12H{x + w - 12}a12 12 0 0 1 12 12" '
                 f'fill="none" stroke="{colour}" stroke-width="2.5" stroke-linecap="round"/>')

    def number(self, cx, cy, n, colour):
        self.add(f'<circle cx="{cx}" cy="{cy}" r="10" fill="{colour}" fill-opacity="0.14" '
                 f'stroke="{colour}" stroke-opacity="0.6"/>')
        self.text(cx, cy + 4, str(n), 11, colour, "middle", 700)

    def pill(self, x, y, words, colour, family=MONO):
        """A small rounded tag that starts at x. Returns the x after it."""
        w = len(words) * 6.7 + 18
        self.add(f'<rect x="{x}" y="{y}" width="{w:.1f}" height="20" rx="10" fill="{colour}" '
                 f'fill-opacity="0.12" stroke="{colour}" stroke-opacity="0.5"/>')
        self.text(x + w / 2, y + 14, words, 11, colour, "middle", 600, family)
        return x + w

    def head(self, x, y, angle, colour):
        size, spread = 9.0, 0.42
        a = (x - size * math.cos(angle - spread), y - size * math.sin(angle - spread))
        b = (x - size * math.cos(angle + spread), y - size * math.sin(angle + spread))
        self.add(f'<path d="M{x:.1f} {y:.1f}L{a[0]:.1f} {a[1]:.1f}L{b[0]:.1f} {b[1]:.1f}z" '
                 f'fill="{colour}"/>')

    def arrow(self, x1, y1, x2, y2, colour=None, dashed=False, head=True):
        """An arrow. Without ``head`` it is the first half of an arrow that
        has its words in the middle of its line."""
        colour = colour or LINE
        angle = math.atan2(y2 - y1, x2 - x1)
        back = 5 if head else 0
        ex, ey = x2 - back * math.cos(angle), y2 - back * math.sin(angle)
        dash = ' stroke-dasharray="4 4"' if dashed else ""
        self.add(f'<path d="M{x1} {y1}L{ex:.1f} {ey:.1f}" stroke="{colour}" stroke-width="1.6" '
                 f'fill="none" stroke-linecap="round"{dash}/>')
        if head:
            self.head(x2, y2, angle, colour)

    def file_icon(self, x, y, colour):
        """A sheet of paper with a folded corner, 26 wide and 34 high."""
        self.add(f'<path d="M{x} {y}h17l9 9v25H{x}z" fill="none" stroke="{colour}" '
                 f'stroke-width="1.6" stroke-linejoin="round"/>')
        self.add(f'<path d="M{x + 17} {y}v9h9" fill="none" stroke="{colour}" stroke-width="1.6" '
                 f'stroke-linejoin="round"/>')
        self.add(f'<path d="M{x + 6} {y + 18}h14M{x + 6} {y + 25}h14" stroke="{colour}" '
                 f'stroke-width="1.4" stroke-linecap="round" stroke-opacity="0.7"/>')

    def cause(self, x, y, words, anchor="middle", code=False):
        """The words at an arrow."""
        self.text(x, y, words, 11 if code else 11.5, SOFT, anchor, 500,
                  MONO if code else SANS)

    def start(self, cx, cy):
        """Where a state diagram starts: a filled dot."""
        self.add(f'<circle cx="{cx}" cy="{cy}" r="5.5" fill="{INK}"/>')

    def end(self, cx, cy):
        """Where a state diagram ends: a filled dot in a ring."""
        self.add(f'<circle cx="{cx}" cy="{cy}" r="8.5" fill="none" stroke="{INK}" '
                 f'stroke-width="1.6"/>')
        self.add(f'<circle cx="{cx}" cy="{cy}" r="4.5" fill="{INK}"/>')

    def stop(self, cx, cy):
        """Where a state diagram stops after an error: a crossed circle."""
        self.add(f'<circle cx="{cx}" cy="{cy}" r="8.5" fill="{CORAL}" fill-opacity="0.12" '
                 f'stroke="{CORAL}" stroke-width="1.6"/>')
        self.add(f'<path d="M{cx - 3.5} {cy - 3.5}l7 7M{cx + 3.5} {cy - 3.5}l-7 7" '
                 f'stroke="{CORAL}" stroke-width="1.6" stroke-linecap="round"/>')

    def write(self, name):
        stem, dot, ending = name.rpartition(".")
        path = pathlib.Path(__file__).with_name(f"{stem}{SUFFIX}{dot}{ending}")
        path.write_text("\n".join(self.out + ["</svg>"]) + "\n", encoding="utf-8")
        print("wrote", path.name)


def chip(p, x, y, w, h, colour, title, line=None, code=False, note=None):
    """A tinted box with a centred title and, below it, one quieter line.
    ``code`` shows that line as a file name; ``note`` is a third, quiet line."""
    p.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{colour}" '
          f'fill-opacity="0.12" stroke="{colour}" stroke-opacity="0.7" stroke-width="1.4"/>')
    middle = x + w / 2
    if line is None:
        p.text(middle, y + h / 2 + 5, title, 15, INK, "middle", 600)
        return
    top = y + h / 2 - (11 if note else 3)
    p.text(middle, top, title, 15, INK, "middle", 600)
    if code:
        p.mono(middle, top + 19, line, colour, 12, "middle")
    else:
        p.text(middle, top + 19, line, 12, SOFT, "middle")
    if note:
        p.text(middle, top + 36, note, 12, SOFT, "middle")


# =============================================================================
# session.svg: the states of a full experiment, from Run All to the plots
# The layout is the one of the first page of diagrams.drawio (drawn by hand).
# =============================================================================
def block(p, x, y, w, h, colour, title, line=None):
    """A state: a box with square corners in a strong tint, a centred title
    and, below it, one quieter line."""
    p.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{colour}" fill-opacity="0.5" '
          f'stroke="{colour}" stroke-opacity="0.5" stroke-width="1.4"/>')
    middle = x + w / 2
    if line is None:
        p.text(middle, y + h / 2 + 5, title, 15, INK, "middle", 600)
        return
    p.text(middle, y + h / 2 - 3, title, 15, INK, "middle", 600)
    p.add(f'<text x="{middle}" y="{y + h / 2 + 16}" font-size="12" fill="{INK}" '
          f'fill-opacity="0.75" text-anchor="middle" font-family="{SANS}">{escape(line)}</text>')


def session():
    p = Picture(926, 408, (
        "The states of a full experiment notebook, in three parts. Part 1, "
        "before the first window opens: read the config (YAML), check the "
        "sound files and the questions, load the sound (sound card or OSC), "
        "build the trials in random order. An error stops the notebook. "
        "Part 2, the visible windows, as an example: welcome, then Continue; "
        "questionnaire, then Submit; the listening test, until the last "
        "trial; thank-you, then Continue, and the last window closes. The "
        "listening test saves to the results file after every trial. Part 3, "
        "back in the notebook: the results file gives a summary and plots in "
        "the notebook. Part 3 could be skipped if you send the notebook file "
        "directly to participants."))
    rows = [(24, "1  BEFORE THE FIRST WINDOW OPENS", 245),
            (156, "2  VISIBLE WINDOWS (EXAMPLE)", 213),
            (286, "3  BACK IN THE NOTEBOOK", 178)]
    for y, name, width in rows:
        # the row's name on a small box of its own, and the row's band
        p.add(f'<rect x="2" y="{y - 22}" width="{width}" height="16" fill="{WINDOW}"/>')
        p.text(2 + width / 2, y - 10, name, 11, SOFT, "middle", 700, spacing="0.08em")
        p.add(f'<rect x="2" y="{y}" width="922" height="84" fill="{WINDOW}"/>')

    # --- 1: the setup cells, no window --------------------------------------
    p.start(24, 66)
    p.arrow(31, 66, 45, 66)
    setup = [(46, "Read config", "YAML"),
             (247, "Check", "sound files, questions"),
             (447, "Load sound", "sound card or OSC"),
             (648, "Build trials", "random order")]
    for i, (x, title, line) in enumerate(setup):
        block(p, x, 36, 158, 60, AMBER, title, line)
        if i:
            p.arrow(setup[i - 1][0] + 160, 66, x - 1, 66)
    p.arrow(808, 66, 858, 66, CORAL)
    p.cause(833, 59, "error")
    p.stop(868, 66)
    p.cause(868, 90, "notebook stops")

    # --- 2: the participant's part ------------------------------------------
    p.start(20, 198)
    p.arrow(27, 198, 56, 198)
    stages = [(57, "Welcome", INDIGO, None),
              (258, "Questionnaire", PURPLE, "Continue"),
              (458, "Listening test", GREEN, "Submit"),
              (659, "Thank you", INDIGO, "last trial")]
    for i, (x, title, colour, cause) in enumerate(stages):
        block(p, x, 168, 136, 60, colour, title)
        if i:
            before = stages[i - 1][0] + 138
            p.arrow(before, 198, x - 1, 198)
            p.cause((before + x - 1) / 2, 191, cause)
    p.arrow(797, 198, 858, 198)
    p.cause(827.5, 191, "Continue")
    p.end(868, 198)
    p.cause(868, 222, "last window closes")

    # --- 3: what is written, and what the notebook shows afterwards ----------
    p.arrow(526, 230, 526, 253, head=False)
    p.cause(526, 267, "saved after every trial")
    p.arrow(526, 273, 526, 297)
    block(p, 458, 298, 136, 60, GREEN, "Results file")
    p.arrow(596, 328, 646, 328)
    block(p, 647, 298, 160, 60, TEAL, "Summary and plots", "in the notebook")
    p.cause(727, 387, "this could be skipped if you send")
    p.cause(727, 401, "the .ipynb directly to participants")
    p.write("session.svg")


# =============================================================================
# architecture.svg: the parts of the repository and what goes between them
# =============================================================================
def architecture():
    p = Picture(900, 516, (
        "How the repository is built. You edit a YAML config in configs/ and "
        "run a notebook in examples/, which calls the package whispy/. In "
        "the package, utils/ loads and checks the config and the sound "
        "files, and the config goes to every part. screens.py builds the "
        "trials and gives the screens to runners.py, which runs them: it "
        "gives one screen at a time to ui/, which shows the windows and "
        "gives the answers back. ui/ calls play in interfaces/, which plays "
        "the sound. After every trial, runners.py gives the rows to utils/, "
        "which saves the results, makes the summaries and draws the plots. "
        "You get the results as CSV files in examples/results/ and the plots "
        "as PNG files in examples/results/plots/."))

    # --- what the researcher touches ----------------------------------------
    p.label(2, 14, "YOU EDIT AND RUN")
    chip(p, 2, 24, 436, 60, AMBER, "A config", "configs/<test>.yml", code=True)
    p.arrow(440, 54, 461, 54)
    chip(p, 462, 24, 436, 60, PURPLE, "A notebook", "examples/full_experiment_<test>.ipynb",
         code=True)
    p.arrow(680, 86, 680, 125)
    p.cause(691, 110, "calls", "start")

    # --- the package ----------------------------------------------------------
    p.label(2, 118, "THE PACKAGE", "whispy/")
    p.box(2, 126, 896, 286, fill=WINDOW, stroke=INDIGO, opacity="0.55")
    chip(p, 20, 140, 860, 56, LINE, "Load and check the config and the sound files",
         "utils/config.py · utils/stimuli_checks.py", code=True)
    parts = [("Build the trials", CORAL, "screens.py", "random or adaptive"),
             ("Run them", INDIGO, "runners.py", "trial after trial"),
             ("Show the windows", PURPLE, "ui/", "in one window"),
             ("Play the sound", TEAL, "interfaces/", "sound card or OSC")]
    for i, (title, colour, code, note) in enumerate(parts):
        x = 20 + i * 236
        chip(p, x, 228, 152, 74, colour, title, code, code=True, note=note)
        p.arrow(x + 76, 198, x + 76, 227, AMBER)
    p.cause(214, 217, "the config, to every part")
    p.arrow(174, 265, 255, 265)
    p.cause(214, 258, "the screens")
    p.arrow(410, 254, 491, 254)
    p.cause(450, 247, "one screen")
    p.arrow(490, 276, 409, 276)
    p.cause(450, 292, "its answers")
    p.arrow(646, 265, 727, 265)
    p.cause(686, 258, "play(id)", code=True)
    p.arrow(332, 304, 332, 339)
    p.cause(343, 326, "the rows, after every trial", "start")
    chip(p, 20, 340, 388, 56, LINE, "Save the results", "utils/results.py", code=True)
    p.arrow(410, 368, 491, 368)
    p.cause(450, 361, "the results")
    chip(p, 492, 340, 388, 56, LINE, "Summarize and plot",
         "utils/summaries.py · utils/plotting.py", code=True)

    # --- what comes out -------------------------------------------------------
    p.label(2, 444, "YOU GET")
    p.arrow(216, 398, 216, 451, GREEN)
    chip(p, 2, 452, 436, 60, GREEN, "Results", "examples/results/*.csv", code=True)
    p.arrow(684, 398, 684, 451, GREEN)
    chip(p, 462, 452, 436, 60, GREEN, "Plots", "examples/results/plots/*.png", code=True)
    p.write("architecture.svg")


if __name__ == "__main__":
    for theme in THEMES:
        use(theme)
        session()
        architecture()
