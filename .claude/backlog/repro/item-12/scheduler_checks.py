"""Repro for the scheduler beat. Run from the repo root:

    conda run -n whispy python .claude/backlog/repro/item-12/scheduler_checks.py <section>

Sections: mixed, degenerate, split, all
"""
import os
import sys
import traceback

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.getcwd())

import whispy  # noqa: E402


def exp(*sections, block_name="B"):
    block = [{"block_name": block_name}] if block_name is not None else []
    block += [{"section": s} for s in sections]
    return [{"block": block}]


def attempt(label, call):
    try:
        out = call()
        print(f"  {label}: OK -> {out}")
    except Exception as error:  # noqa: BLE001
        print(f"  {label}: {type(error).__name__}: {error}")


def mixed():
    print("== mixed id types in one section (numbers and names) ==")
    handler_keys = {1: "ref.wav", 2: "a.wav", 3: "b.wav", "anchor": "anchor.wav"}
    experiment = exp({"section_name": "S", "attribute": "difference",
                      "reference": 1, "test": [2, 3, "anchor"]})
    cfg = {"experiment": experiment}
    for randomize in (False, True):
        lost = 0
        screens = whispy.mushra_screens(
            cfg, randomize_conditions=randomize, random_seed=1)
        ids = screens[0]["test"]
        for stimulus in ids:
            # both handlers look an id up with self.stimuli[stimulus]; the
            # newer UIs retry with str(id)
            if stimulus not in handler_keys and str(stimulus) not in handler_keys:
                lost += 1
        print(f"  mushra randomize_conditions={randomize}: test={ids!r} "
              f"types={[type(i).__name__ for i in ids]} "
              f"ids the handler cannot find: {lost} of {len(ids)}")

    # scale testing: per_stimulus_questions is looked up by the same id
    cfg = {"experiment": exp({"section_name": "S", "test": [2, 3, "anchor"]}),
           "trial": {"task": "rate"},
           "questions": ["COMMON"],
           "per_stimulus_questions": {2: ["OWN-2"], 3: ["OWN-3"],
                                      "anchor": ["OWN-anchor"]}}
    for randomize in (False, True):
        screens = whispy.scale_test_screens(
            cfg, randomize_conditions=randomize, random_seed=1)
        got = {repr(s["stimulus"]): s["questions"] for s in screens}
        wrong = sum(1 for s in screens if s["questions"] == ["COMMON"])
        print(f"  scale randomize_conditions={randomize}: {got} "
              f"screens with the wrong questions: {wrong} of {len(screens)}")

    print("  int and float in one list:")
    for randomize in (False, True):
        screens = whispy.mushra_screens(
            {"experiment": exp({"test": [1, 2, 0.5]})},
            randomize_conditions=randomize, random_seed=1)
        print(f"    randomize_conditions={randomize}: {screens[0]['test']!r}")


def degenerate():
    print("== degenerate experiment blocks ==")
    sched = lambda e, **k: [  # noqa: E731
        (s["section_name"], list(s["test"]), s["progress"])
        for s in whispy.ExperimentScheduler(experiment=e, random_seed=1, **k)]
    attempt("empty `test: []` between two sections", lambda: sched(
        exp({"section_name": "S1", "test": [1]},
            {"section_name": "S2", "test": []},
            {"section_name": "S3", "test": [2]})))
    attempt("only section has `test: []` (mushra_screens)",
            lambda: whispy.mushra_screens(
                {"experiment": exp({"section_name": "S1", "test": []})}))
    attempt("block without block_name", lambda: sched(
        exp({"section_name": "S1", "test": [1]}, block_name=None)))
    attempt("section without test", lambda: sched(
        exp({"section_name": "S1", "reference": 1})))
    attempt("`test: 5` (a scalar, not a list)", lambda: sched(
        exp({"section_name": "S1", "test": 5})))
    attempt("`test: abc` (a string), randomized", lambda: sched(
        exp({"section_name": "S1", "test": "abc"})))
    attempt("`test: abc` (a string), fixed order", lambda: sched(
        exp({"section_name": "S1", "test": "abc"}),
        randomize_conditions=False))
    attempt("`test: 12` given as text '12', fixed order", lambda: sched(
        exp({"section_name": "S1", "test": "12"}),
        randomize_conditions=False))
    attempt("section is null (`- section:` with nothing below)", lambda: sched(
        [{"block": [{"block_name": "B"}, {"section": None}]}]))
    attempt("block is a mapping, not a list", lambda: sched(
        [{"block": {"block_name": "B", "section": {"test": [1]}}}]))
    eight = exp({"section_name": "S", "test": list(range(8))})
    for value in (0, -1, 2.5, "3", None, True):
        attempt(f"max_conditions_per_gui={value!r} with 8 conditions",
                lambda value=value: sched(eight, max_conditions_per_gui=value))


def split():
    print("== split above max_conditions_per_gui (default 7) ==")
    for n in (7, 8, 9, 14, 15):
        screens = whispy.mushra_screens(
            {"experiment": exp({"reference": "ref", "test": list(range(n))})},
            random_seed=1)
        print(f"  {n} conditions -> screens of {[len(s['test']) for s in screens]}")


SECTIONS = {"mixed": mixed, "degenerate": degenerate, "split": split}

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name, function in SECTIONS.items():
        if which in (name, "all"):
            try:
                function()
            except Exception:  # noqa: BLE001
                traceback.print_exc()
