"""Throwaway repros for the ui-trials beat. Run from the repo root:
conda run -n whispy python .claude/backlog/repro/item-12/ui_trials_checks.py <section>
sections: autorepeat | dupqid | mushrastop | mushrastop-hook | autoplayrt | interrupt
mushrastop: plain Python (PyQt6 aborts the process on an exception in a slot)
mushrastop-hook: with a sys.excepthook installed, as a Jupyter kernel has
"""
import os, sys, copy, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.getcwd())
from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QApplication
import whispy
from whispy.interfaces import StimuliHandler
from whispy.ui import NAFC, ABX, ScaleTest, DragAndDropMUSHRA
from whispy.ui.base import ensure_qapplication
from whispy.utils import read_config

class Stub(StimuliHandler):
    def __init__(self, ids, fail_stop=False):
        self.stimuli = {i: {} for i in ids}; self.loop = False
        self.plays = []; self.stops = 0; self.fail_stop = fail_stop
    def play(self, s): self.plays.append(s)
    def stop(self, stimulus=None):
        self.stops += 1
        if self.fail_stop: raise RuntimeError("stop failed (simulated)")

app = ensure_qapplication()
pump = QApplication.processEvents
META = {"block": 1, "section": 1, "trial_id": 1, "block_name": "b", "section_name": "s"}

def key(target, k, repeat=False):
    QApplication.sendEvent(target, QKeyEvent(
        QEvent.Type.KeyPress, k, Qt.KeyboardModifier.NoModifier, "", repeat))

def autorepeat():
    # A held key sends auto-repeat KeyPress events (about 30 per second).
    cfg = read_config("configs/staircase_n_afc.yml")
    cfg = copy.deepcopy(cfg); cfg["test"]["single_replay"] = True
    cfg["test"]["autoplay"] = False; cfg["test"]["shuffle_choices"] = False
    h = Stub(["ref", "lvl"])
    n = NAFC(screen={"test": ["ref", "ref", "lvl"], "correct": "lvl", **META},
             stimuli_handler=h, n_afc_config=cfg, blocking=False)
    pump()
    key(n._host, Qt.Key.Key_1)                  # the real press
    for _ in range(14): key(n._host, Qt.Key.Key_1, repeat=True)  # held 0.5 s
    print("NAFC: 1 press + 14 auto-repeats of key 1 -> plays:", len(h.plays),
          "play_count:", n._play_counts[n._choice_buttons[0]])
    before = len(h.plays)
    key(n._host, Qt.Key.Key_1)                  # the participant's one replay
    print("NAFC: next real press of key 1 plays:", len(h.plays) - before, "(expected 1)")
    n._remove_key_handling()
    # ScaleTest: Space restarts playback on every repeat
    scfg = read_config("configs/scale_testing.yml")
    h2 = Stub([1])
    s = ScaleTest(screen={"stimulus": 1, **META}, stimuli_handler=h2,
                  scale_test_config=scfg, blocking=False)
    pump()
    key(s._host, Qt.Key.Key_Space)
    for _ in range(14): key(s._host, Qt.Key.Key_Space, repeat=True)
    print("ScaleTest: 1 press + 14 auto-repeats of Space -> play() calls:", len(h2.plays))
    s._remove_key_handling()

def dupqid():
    scfg = copy.deepcopy(read_config("configs/scale_testing.yml"))
    q = {"id": "quality", "prompt": "Overall quality", "interaction_method": "buttons",
         "range": [1, 5]}
    q2 = dict(q, prompt="Loudness")
    scfg["questions"] = [q, q2]
    h = Stub([1])
    s = ScaleTest(screen={"stimulus": 1, **META}, stimuli_handler=h,
                  scale_test_config=scfg, blocking=False)
    pump()
    s._on_play_clicked()
    s._on_scale_button_clicked(s._questions[0], 4)   # only the first question
    print("questions shown:", len(s._questions), "answered by participant: 1",
          "gate passes:", s._all_complete())
    s._on_submit_clicked(); pump()
    print(s.get_results()[["question", "prompt", "answer"]].to_string())

def mushrastop():
    hook_calls = []
    if sys.argv[1].endswith("-hook"):
        sys.excepthook = lambda *a: hook_calls.append(a[1])
    cfg = read_config("configs/drag_and_drop_mushra.yml")
    screen = whispy.mushra_screens(cfg)[0]
    ids = [screen["reference"]] + list(screen["test"])
    for fail in (False, True):
        h = Stub(ids, fail_stop=fail)
        m = DragAndDropMUSHRA(screen=screen, stimuli_handler=h,
                              drag_and_drop_mushra=cfg, blocking=False)
        pump()
        view = m.drag_area.view
        errors = []
        for name in list(view._tiles):
            try: view._set_active_tile(name, allow_reference_fallback=False)
            except Exception as e: errors.append(repr(e))
        released = []
        orig = m.unblock
        m.unblock = lambda: (released.append(1), orig())
        try: m._on_continue_clicked()
        except Exception as e: errors.append("continue: " + repr(e))
        print(f"stop() fails={fail}: tiles={len(view._tiles)} heard={len(view._activated_once)}"
              f" gate={view.all_tiles_activated_once()} trial released={bool(released)}"
              f" rt={m._rt} key filter still installed={m._key_filter_installed}"
              f" raised={len(errors)} tracebacks to excepthook={len(hook_calls)}"
              f" handler.stops={h.stops}", flush=True)
        m._remove_key_handling()

def autoplayrt():
    cfg = copy.deepcopy(read_config("configs/staircase_n_afc.yml"))
    cfg["test"]["autoplay"] = True; cfg["test"]["autoplay_gap"] = 0.0
    cfg["test"]["shuffle_choices"] = False
    for interrupt in (False, True):
        h = Stub(["ref", "lvl"])
        n = NAFC(screen={"test": ["ref", "ref", "lvl"], "correct": "lvl", **META},
                 stimuli_handler=h, n_afc_config=cfg, blocking=False)
        t0 = time.time()
        # stub durations are 1 s each: run-through ends about 3 s after start
        end = t0 + (2.5 if interrupt else 3.3)
        while time.time() < end: pump(); time.sleep(0.01)
        for i in range(3): n._on_choice_clicked(n._choices[i], n._choice_buttons[i])
        time.sleep(0.2)
        n._on_submit_clicked()
        print(f"interrupted at 2.5 s={interrupt}: submit {time.time()-t0:.2f} s after"
              f" screen shown, rt={n._rt:.2f} s")

def interrupt():
    # A kernel interrupt (or any error) while a trial is on screen: the run
    # function closes the host, but nobody ends the trial itself.
    import gc
    from PyQt6.QtWidgets import QLineEdit
    from whispy.ui import Questionnaire, ExperimentHost
    from whispy.ui.base import _BaseUIWindow
    for test in ("abx", "staircase"):
        orig = _BaseUIWindow.wait_until_closed
        def stop_here(self):
            if hasattr(self, "_on_play_clicked"): self._on_play_clicked("A")
            for _ in range(20): pump(); time.sleep(0.01)   # lets N-AFC autoplay start
            raise KeyboardInterrupt
        _BaseUIWindow.wait_until_closed = stop_here
        host = ExperimentHost(design={"window_size": [1000, 700]})
        if test == "abx":
            cfg = read_config("configs/abx.yml")
            ids = sorted({p[k] for p in cfg["pairs"] for k in ("a", "b")}, key=str)
            h = Stub(ids)
            run = lambda: whispy.run_abx(whispy.abx_screens(cfg), h, cfg, parent=host)
        else:
            cfg = copy.deepcopy(read_config("configs/staircase_n_afc.yml"))
            cfg["test"]["autoplay"] = True
            h = Stub([cfg["trial"]["standard"]] + list(cfg["trial"]["levels"]))
            run = lambda: whispy.run_staircase(whispy.Staircase.from_config(cfg), h, cfg, parent=host)
        try: run()
        except KeyboardInterrupt: pass
        _BaseUIWindow.wait_until_closed = orig
        gc.collect(); pump()
        plays0, stops0 = len(h.plays), h.stops
        print(f"{test}: interrupted mid-trial: host visible={host.isVisible()}"
              f" plays so far={plays0} handler.stop() calls={stops0}")
        t0 = time.time()
        while time.time() < t0 + 3.0: pump(); time.sleep(0.01)
        print(f"{test}: play() calls in the 3 s after the window closed: {len(h.plays)-plays0}")
        # the next window in the same kernel: the consent questionnaire
        host2 = ExperimentHost(design={"window_size": [1000, 700]})
        q = Questionnaire(questionnaire="configs/questionnaires/questionnaire_consent.yml",
                          blocking=False, parent=host2)
        pump()
        edit = host2.findChildren(QLineEdit)[0]
        edit.setFocus(); plays1 = len(h.plays)
        typed = "ab12x"
        for ch in typed:
            QApplication.sendEvent(edit, QKeyEvent(
                QEvent.Type.KeyPress, ord(ch.upper()), Qt.KeyboardModifier.NoModifier, ch))
        print(f"{test}: typed {typed!r} into the first text field -> field holds"
              f" {edit.text()!r}, play() calls caused: {len(h.plays)-plays1}")
        host2._allow_close = True; host2.close(); pump()

{"interrupt": interrupt, "autorepeat": autorepeat, "dupqid": dupqid, "mushrastop": mushrastop, "mushrastop-hook": mushrastop,
 "autoplayrt": autoplayrt}[sys.argv[1]]()
