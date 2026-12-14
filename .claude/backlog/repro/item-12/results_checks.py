"""Results beat repro. Run: conda run -n whispy python .claude/backlog/repro/item-12/results_checks.py"""
import tempfile, traceback
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from whispy.utils.results import save_results, ResultsAutosaver
from whispy.utils.summaries import abx_summary
from whispy.utils.plotting import Plotting

df = pd.DataFrame({"a": [1]})

def section(t): print(f"\n=== {t}")

section("1 numeric participant id poisons the fallback number")
d = tempfile.mkdtemp()
print(save_results(df, "abx", d, participant_id="9999").name)
try:
    print(save_results(df, "abx", d).name)
except Exception as e:
    print("save without id RAISED:", type(e).__name__, e)
d = tempfile.mkdtemp()
print(save_results(df, "abx", d, participant_id="0412").name)
print("next fallback:", save_results(df, "abx", d).name, "(expected abx_0001_...)")

section("2 another experiment's name that extends this one is counted")
d = tempfile.mkdtemp()
print(save_results(df, "abx_2", d).name)
print("abx fallback:", save_results(df, "abx", d).name, "(expected abx_0001_...)")

section("3 save_plot overwrites inside one second")
d = tempfile.mkdtemp()
P = Plotting()
paths = []
for i in range(3):
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, i])
    paths.append(P.save_plot(fig, name="staircase", results_dir=d))
    plt.close(fig)
print("saved 3 figures, files on disk:", len(list((Path(d) / "plots").iterdir())), "distinct paths:", len(set(paths)))

section("4 autosaver file before the first trial is not readable")
d = tempfile.mkdtemp()
a = ResultsAutosaver("abx", d)
a.save(pd.DataFrame())
print("size:", a.path.stat().st_size)
for f in (abx_summary, P.plot_abx_rt_boxplot):
    try:
        f(a.path)
    except Exception as e:
        print(f.__name__, "RAISED:", type(e).__name__, e)

section("5 abx plot vs abx_summary without section_name, and with > 8 groups")
r = pd.DataFrame({"a": [1, 1], "b": [2, 2], "x": [1, 2], "correct_bool": [True, False], "rt": [1.0, 2.0]})
print(abx_summary(r))
try:
    P.plot_abx_accuracy_by_section(r, save=False)
    print("plot ok")
except Exception as e:
    print("plot RAISED:", type(e).__name__, e)
r9 = pd.DataFrame({"section_name": [f"p{i}" for i in range(10)], "correct_bool": [True] * 10, "rt": [1.0] * 10})
try:
    fig, ax = plt.subplots()
    P.plot_abx_accuracy_by_section(r9, ax=ax)
    print("10 groups: bars", len(ax.patches), "distinct colors", len({p.get_facecolor() for p in ax.patches}))
except Exception as e:
    print("10 groups RAISED:", type(e).__name__, e)

section("6 correct_bool after a CSV round trip with a missing value / text")
d = tempfile.mkdtemp()
p = Path(d) / "x.csv"
p.write_text("section_name,correct_bool,rt\np,True,1\np,False,1\np,False,1\np,,1\n")
print(pd.read_csv(p)["correct_bool"].tolist(), abx_summary(p).loc["overall"].tolist())
p.write_text("section_name,correct_bool,rt\np,TRUE,1\np,FALSE,1\np,FALSE,1\np,no,1\n")
print(pd.read_csv(p)["correct_bool"].tolist(), abx_summary(p).loc["overall"].tolist(), "(expected 1 of 4 correct)")

section("7 abx results without correct_bool: plot invents it from 'correct' (A/B)")
r = pd.DataFrame({"section_name": ["p"] * 4, "correct": list("ABAB"), "selected": list("BABA"), "rt": [1.0] * 4})
fig, ax = plt.subplots()
try:
    P.plot_abx_accuracy_by_section(r, ax=ax)
    print("all 4 answers wrong, bar height:", ax.patches[0].get_height())
except Exception as e:
    print("RAISED:", type(e).__name__, e)
