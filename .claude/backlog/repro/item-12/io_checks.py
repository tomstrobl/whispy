"""Repro for the io beat. Run: conda run -n whispy python .claude/backlog/repro/item-12/io_checks.py"""
import os, tempfile, traceback
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import pandas as pd
import whispy
from whispy.utils import read_config

print("testing", whispy.__file__)
REPO = os.path.dirname(os.path.dirname(os.path.abspath(whispy.__file__)))
CFG = os.path.join(REPO, "configs")
tmp = tempfile.mkdtemp()


def show(label, fn):
    try:
        print(f"[{label}] ->", repr(fn())[:300])
    except BaseException as e:
        tb = traceback.extract_tb(e.__traceback__)[-1]
        print(f"[{label}] RAISED {type(e).__name__}: {str(e)[:160]}"
              f"  at {os.path.basename(tb.filename)}:{tb.lineno}")


print("== A: abx_summary on a CSV with non-boolean correct_bool")
for name, t, f in [("python", "True", "False"), ("excel-de", "WAHR", "FALSCH"),
                   ("yes/no", "yes", "no"), ("lower", "true", "false"),
                   ("01", "1", "0")]:
    p = os.path.join(tmp, f"abx_{name.replace('/', '')}.csv")
    with open(p, "w") as fh:
        fh.write("section_name,correct_bool\n")
        fh.write("".join(f"p1,{v}\n" for v in [t, f, f, f]))
    show(name + " (truth 25.0)",
         lambda: whispy.abx_summary(p).loc["overall", "percent_correct"])
p = os.path.join(tmp, "abx_semicolon.csv")
with open(p, "w") as fh:
    fh.write("section_name;correct_bool\np1;True\np1;False\n")
show("semicolon CSV", lambda: whispy.abx_summary(p))

print("== B: scale_test_summary")
df = pd.DataFrame({"stimulus": [1, 2, 10, 1], "question": ["q"] * 4,
                   "answer": ["3", "4", "5", "n/a"]})
show("order of numeric ids", lambda: list(whispy.scale_test_summary(df).index))
p = os.path.join(tmp, "scale_comma.csv")
with open(p, "w") as fh:
    fh.write('stimulus,question,answer\ns1,q,"3,5"\ns1,q,"4,5"\ns2,q,2\n')
show("decimal comma answers (truth s1=4.0)",
     lambda: whispy.scale_test_summary(p).to_dict())

print("== C: abx_screens config values")
base = read_config(os.path.join(CFG, "abx.yml"))


def abx(**exp):
    c = dict(base); c["experiment"] = {**(base.get("experiment") or {}), **exp}
    return c


def abx_trial(**tr):
    c = dict(base); c["trial"] = {**base["trial"], **tr}
    return c


show("repetitions: null", lambda: len(whispy.abx_screens(abx(repetitions=None))))
show("repetitions: 2.9", lambda: len(whispy.abx_screens(abx(repetitions=2.9))))
show("repetitions: two", lambda: len(whispy.abx_screens(abx(repetitions="two"))))
show("seed: [1]", lambda: len(whispy.abx_screens(abx(seed=[1]))))
order = lambda c: [(s["a"], s["b"]) for s in whispy.abx_screens(c)]
show("shuffle_trials: 'false' keeps config order?",
     lambda: order(abx(shuffle_trials="false")) == order(abx(shuffle_trials=False)))
show("task: (empty) passes abx_screens",
     lambda: whispy.abx_screens(abx_trial(task=None))[0]["task"])
c = dict(base); c["pairs"] = [{"a": None, "b": 2}]
show("pair a: (empty) passes", lambda: whispy.abx_screens(c)[0])
c = dict(base); c["pairs"] = {"a": 1, "b": 2}
show("pairs as one mapping", lambda: whispy.abx_screens(c))
empty = os.path.join(tmp, "empty.yml"); open(empty, "w").close()
show("empty file -> abx_screens", lambda: whispy.abx_screens(empty))
show("empty file -> Staircase.from_config",
     lambda: whispy.Staircase.from_config(empty))
show("empty file -> mushra_screens", lambda: whispy.mushra_screens(empty))
show("empty file -> scale_test_screens",
     lambda: whispy.scale_test_screens(empty))

print("== D: staircase config values")
sbase = read_config(os.path.join(CFG, "staircase_n_afc.yml"))


def sc(trial=None, test=None, **rule):
    c = dict(sbase)
    c["staircase"] = {**(sbase.get("staircase") or {}), **rule}
    if trial: c["trial"] = {**sbase["trial"], **trial}
    if test is not None: c["test"] = test
    return c


show("start_index: null", lambda: whispy.Staircase.from_config(sc(start_index=None)))
show("start_index: 1.5", lambda: whispy.Staircase.from_config(sc(start_index=1.5)).next_screen()["correct"])
show("start_index: -1.5", lambda: whispy.Staircase.from_config(sc(start_index=-1.5)).get_results().shape)
show("n_down: '2'", lambda: whispy.simulate_staircase(sc(n_down="2")).get_results().shape)
show("max_trials: 5.5", lambda: whispy.simulate_staircase(sc(max_trials=5.5)).get_results().shape)
show("step: 0", lambda: whispy.simulate_staircase(sc(step=0)).get_results().shape)
show("test.n_choices: three", lambda: whispy.Staircase.from_config(sc(test={"n_choices": "three"})))
show("test.n_choices: 2.9", lambda: len(whispy.Staircase.from_config(sc(test={"n_choices": 2.9})).next_screen()["test"]))
show("test: [list]", lambda: whispy.Staircase.from_config(sc(test=[3])))
show("trial.standard: (empty)", lambda: whispy.Staircase.from_config(sc(trial={"standard": None})).next_screen()["test"])
show("trial.task: (empty)", lambda: whispy.Staircase.from_config(sc(trial={"task": None})).next_screen()["task"])
show("levels with empty item", lambda: whispy.Staircase.from_config(sc(trial={"levels": [1, None, 3]})).next_screen()["correct"])
show("levels: '1, 2, 3' (string)", lambda: whispy.Staircase.from_config(sc(trial={"levels": "1, 2, 3"})))

print("== E: an empty task reaches the window")
class StubHandler:
    def play(self, stimulus): pass
    def stop(self, stimulus=None): pass
from whispy.ui import NAFC, ABX
s = whispy.Staircase.from_config(sc(trial={"task": None})).next_screen()
show("NAFC with task None", lambda: NAFC(screen=s, stimuli_handler=StubHandler(), blocking=False))
s = whispy.Staircase.from_config(sc(trial={"task": 42})).next_screen()
show("NAFC with task 42", lambda: NAFC(screen=s, stimuli_handler=StubHandler(), blocking=False))
a = whispy.abx_screens(abx_trial(task=None))[0]
show("ABX with task None", lambda: ABX(screen=a, stimuli_handler=StubHandler(), blocking=False))

print("== F: read_config / load_design")
dup = os.path.join(tmp, "dup.yml")
open(dup, "w").write("ui:\n  a: 1\nui:\n  b: 2\n")
show("duplicate top-level key", lambda: read_config(dup))
lst = os.path.join(tmp, "list.yml"); open(lst, "w").write("- a\n- b\n")
show("load_design(path=list file)", lambda: whispy.utils.load_design(path=lst))
show("load_design(overrides=list file) ignored", lambda: len(whispy.utils.load_design(lst)) == len(whispy.utils.load_design()))
bom = os.path.join(tmp, "bom.yml"); open(bom, "wb").write(b"\xef\xbb\xbftrial:\n  task: x\n")
show("UTF-8 BOM file keys", lambda: list(read_config(bom)))

print("== G: does the pre-flight check see the empty ids?")
from whispy.utils import check_stimuli
demo = os.path.join(REPO, "examples", "demo_stimuli")
show("check_stimuli, staircase standard empty", lambda: check_stimuli(sc(trial={"standard": None}), os.path.join(demo, "staircase"), strict=True))
c = dict(base); c["pairs"] = [{"a": None, "b": base["pairs"][0]["b"]}]
show("check_stimuli, abx pair a empty", lambda: check_stimuli(c, os.path.join(demo, "abx"), strict=True))

print("== H: what the handler does with the empty id")
from whispy.interfaces import build_stimuli_handler
h = build_stimuli_handler(c, os.path.join(demo, "abx"), loop=False)
show("SoundDevice.play(None)", lambda: h.play(None))
