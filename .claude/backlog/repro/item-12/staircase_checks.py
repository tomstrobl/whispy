"""Staircase bug hunt repros. Run from the repo root:
    conda run -n whispy python .claude/backlog/repro/item-12/staircase_checks.py <section>
Sections: none numpy types threshold standard rt label returns clock  (or: all)
"""
import os
import sys
import time

sys.path.insert(0, os.getcwd())          # the checkout we are run from
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import whispy                              # noqa: E402
from whispy.utils import read_config       # noqa: E402

CFG = "configs/staircase_n_afc.yml"


def sec_none():
    """The documented build_screen=None loop cannot record one trial."""
    s = whispy.Staircase([1, 2, 3, 4])     # build_screen=None, as documented
    try:
        s.update(True)
    except Exception as e:
        print("update() with build_screen=None:", type(e).__name__, e)
    try:
        s.next_screen()
    except Exception as e:
        print("next_screen() with build_screen=None:", type(e).__name__, e)
    print("trials recorded:", len(s.get_results()))


def sec_numpy():
    """NumPy integer levels: threshold() returns the mean index, not level."""
    import numpy as np
    answers = [True, True, False, True, True, False, True, True, False,
               True, True, False, True, True, False]
    for name, levels in [
            ("list of int", list(range(10, 21))),
            ("np.arange (int64)", np.arange(10, 21)),
            ("np.float32", np.arange(10, 21, dtype=np.float32)),
            ("np.float64", np.arange(10, 21, dtype=np.float64))]:
        s = whispy.Staircase(levels, start_index=10, max_reversals=6,
                             build_screen=lambda level: {})
        it = iter(answers)
        s.run(lambda screen: next(it))
        print(f"{name:20s} reversal levels {[float(v) for v in s.reversal_levels()]}"
              f" threshold {s.threshold()}")


def sec_types():
    """Bad values in the staircase: block: which error, and which pass."""
    base = read_config(CFG)
    cases = [("n_down", 2.9), ("n_down", None), ("max_trials", None),
             ("max_trials", float("inf")), ("max_trials", "many"),
             ("start_index", None), ("step", True), ("max_trials", 20.7),
             ("reversals_for_threshold", 99), ("reversals_for_big_step", 99)]
    for key, value in cases:
        cfg = dict(base, staircase=dict(base["staircase"], **{key: value}))
        try:
            s = whispy.Staircase.from_config(cfg)
            got = {"n_down": s._n_down, "max_trials": s._max_trials,
                   "step": s._step,
                   "reversals_for_threshold": s._reversals_for_threshold,
                   "reversals_for_big_step": s._reversals_for_big_step}.get(key)
            print(f"{key}: {value!r:8} -> accepted, used as {got!r}")
        except Exception as e:
            print(f"{key}: {value!r:8} -> {type(e).__name__}: {e}")


def sec_threshold():
    """How many simulated runs of the shipped config give a threshold from
    fewer reversals than reversals_for_threshold (4), or from big-step ones."""
    n = 1000
    short = one = none = 0
    worst = 0.0
    for seed in range(n):
        s = whispy.simulate_staircase(CFG, seed=seed)
        r = s.n_reversals
        if r == 0:
            none += 1
        elif r < 4:
            short += 1
            one += r == 1
    print(f"shipped config, {n} seeds: threshold() is None in {none}, "
          f"a number from 1-3 reversals in {short} (from 1 reversal in {one})")
    # reversals_for_threshold above max_reversals is accepted: every
    # reversal is averaged, also the big-step ones
    diffs = []
    for seed in range(n):
        a = whispy.simulate_staircase(CFG, seed=seed, max_trials=200)
        b = whispy.simulate_staircase(CFG, seed=seed, max_trials=200,
                                      reversals_for_threshold=8)
        if a.n_reversals == 6:
            diffs.append(abs(a.threshold() - b.threshold()))
    print(f"reversals_for_threshold=8 with max_reversals=6: accepted; "
          f"threshold differs from the 4-reversal one in "
          f"{sum(d > 0 for d in diffs)} of {len(diffs)} runs, "
          f"max {max(diffs):.2f} levels, mean {sum(diffs)/len(diffs):.2f}")


def sec_standard():
    """A level equal to trial.standard: every button is the correct one."""
    from PyQt6.QtWidgets import QApplication
    from whispy.interfaces import StimuliHandler
    from whispy.ui import NAFC

    class Stub(StimuliHandler):
        stimuli = {}
        loop = False
        def play(self, stimulus): pass
        def stop(self, stimulus=None): pass

    base = read_config(CFG)
    cfg = dict(base, trial=dict(base["trial"], levels=[1, 2, 3, 4]))
    s = whispy.Staircase.from_config(cfg, start_index=0)   # accepted
    print("from_config accepted levels", cfg["trial"]["levels"],
          "with standard", cfg["trial"]["standard"])
    verdicts = []
    for pick in range(3):
        screen = s._build_screen(s.current_level)
        w = NAFC(screen=screen, stimuli_handler=Stub(), n_afc_config=cfg,
                 blocking=False)
        QApplication.processEvents()
        order = list(zip(w._choices, w._choice_buttons))
        order = order[pick + 1:] + order[:pick + 1]      # last click = pick
        for stim, button in order:
            w._on_choice_clicked(stim, button)
        w._on_submit_clicked()
        verdicts.append(bool(w.get_results()["correct_bool"].iloc[0]))
        w._allow_close = True
        w.close()
    print("screen test:", screen["test"], "correct:", screen["correct"])
    print("correct_bool for button 1, 2, 3 chosen:", verdicts)
    sim = whispy.simulate_staircase(
        cfg, start_index=0, p_correct={1: 1.0, 2: .4, 3: .7, 4: .98})
    r = sim.get_results()
    print(f"started at level 1, where every answer is 'correct': "
          f"{int((r['level'] == 1).sum())} of {len(r)} trials at level 1, "
          f"{sim.n_reversals} reversals, threshold {sim.threshold()}")


def sec_rt():
    """With test.autoplay the staircase rt includes the run-through."""
    from PyQt6.QtWidgets import QApplication
    from whispy.interfaces import StimuliHandler
    from whispy.ui import NAFC
    from whispy.ui.base import _BaseUIWindow

    class Stub(StimuliHandler):
        stimuli = {}
        loop = False
        def play(self, stimulus): pass
        def stop(self, stimulus=None): pass

    base = read_config(CFG)
    cfg = dict(base, test=dict(base["test"], autoplay=True))
    cfg["ui"] = dict(base.get("ui") or {}, window_size=[800, 600])
    nafc_rt = []

    def answer(window):
        # wait for the end of the run-through, think 0.5 s, then answer
        while window._autoplay_index < len(window._choice_buttons) \
                or window._autoplay_timer.isActive():
            QApplication.processEvents()
            time.sleep(0.01)
        t = time.time()
        while time.time() - t < 0.5:
            QApplication.processEvents()
            time.sleep(0.01)
        for stim, button in zip(window._choices, window._choice_buttons):
            window._on_choice_clicked(stim, button)
        window._on_submit_clicked()
        nafc_rt.append(float(window.get_results()["rt"].iloc[0]))

    _BaseUIWindow.wait_until_closed = answer
    s = whispy.Staircase.from_config(cfg, max_trials=2)
    results = whispy.run_staircase(s, Stub(), cfg, debug=True)
    for i, row in results.iterrows():
        print(f"trial {row['trial']}: rt in the staircase results "
              f"{row['rt']:.2f} s, rt of the N-AFC window {nafc_rt[i]:.2f} s")


def sec_label():
    """Rows that say a step was taken while the level could not move."""
    n = 1000
    rows = clamped = runs = 0
    for seed in range(n):
        s = whispy.simulate_staircase(CFG, seed=seed)
        r = s.get_results()
        idx = list(r["level_index"]) + [s.current_index]
        c = sum(1 for i, step in enumerate(r["step"])
                if step and idx[i + 1] == idx[i])
        rows += len(r)
        clamped += c
        runs += c > 0
    print(f"shipped config, {n} seeds: {clamped} of {rows} rows have a step "
          f"label although the level did not move, in {runs} runs")
    s = whispy.Staircase([1, 2, 3], build_screen=lambda level: {}, max_trials=4)
    it = iter([True, True, True, True])
    print(s.run(lambda screen: next(it))[["trial", "level_index", "step"]]
          .to_string(index=False))


def sec_returns():
    """A run_trial that returns nothing is recorded as a wrong answer."""
    s = whispy.Staircase.from_config(CFG)
    r = s.run(lambda screen: None)
    print(f"run_trial returned None: {len(r)} trials, "
          f"{int((~r['correct']).sum())} recorded as wrong, no error")
    s = whispy.Staircase.from_config(CFG)
    r = s.run(lambda screen: "False")
    print(f"run_trial returned the string 'False': "
          f"{int(r['correct'].sum())} of {len(r)} recorded as correct")


def sec_clock():
    """A system clock set back during a trial gives a negative rt."""
    real = time.time
    s = whispy.Staircase([1, 2, 3], build_screen=lambda level: {}, max_trials=1)
    s.next_screen()
    whispy.staircase.time.time = lambda: real() - 3600   # clock set back 1 h
    try:
        s.update(True)
    finally:
        whispy.staircase.time.time = real
    print("rt after the clock was set back one hour:",
          round(float(s.get_results()["rt"].iloc[0]), 1), "s")


SECTIONS = {k[4:]: v for k, v in list(globals().items()) if k.startswith("sec_")}
if __name__ == "__main__":
    want = sys.argv[1:] or ["all"]
    for name, fn in SECTIONS.items():
        if "all" in want or name in want:
            print(f"--- {name}: {fn.__doc__.strip().splitlines()[0]}")
            fn()
