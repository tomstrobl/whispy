"""Pass 2 repro, results beat. Run: conda run -n whispy python <this file>"""
import tempfile
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from whispy.utils import save_results
from whispy.utils.plotting import Plotting

tmp = tempfile.mkdtemp()
p = Plotting()

# long form MUSHRA rows: 3 screens, 4 test stimuli each, 2 attributes
rows = []
for trial, (attr, rt) in enumerate([("quality", 10.0), ("quality", 20.0), ("width", 30.0)], 1):
    for stim in ["2", "10", "01", "anchor"]:
        rows.append(dict(block=1, section=trial, trial_id=trial, attribute=attr,
                         reference="ref", test=stim, rating=0.5, rt=rt))
df = pd.DataFrame(rows)

print("== 1 summary distribution with ax=: attributes drawn")
fig, ax = plt.subplots()
p.plot_mushra_summary_distribution(df, ax=ax, save=False)
print("attributes in results:", df.attribute.nunique(), "| title:", ax.get_title())

print("== 2 rt over trials: rolling window counts rows, not screens")
fig, ax = plt.subplots()
p.plot_mushra_rt_over_trials(df, window=2, ax=ax, save=False)
line = ax.lines[0]
print("points:", len(line.get_xdata()), "screens:", df.trial_id.nunique())
print("x:", list(line.get_xdata()))
print("y:", list(line.get_ydata()))
print("expected per screen, window 2: [10, 15, 25]")

print("== 3 rt boxplot: one rt per screen is counted once per stimulus")
fig, ax = plt.subplots()
p.plot_mushra_rt_boxplot(pd.concat([df, df.iloc[:1].assign(trial_id=4, rt=100.0)]), ax=ax, save=False)
print("median drawn:", ax.lines and [l.get_ydata()[0] for l in ax.lines if len(set(l.get_ydata())) == 1][-1],
      "| median over the 4 screens (10,20,30,100):", 25.0)

print("== 4 mean ratings: x axis order")
fig, ax = plt.subplots()
p.plot_mushra_mean_ratings(df, ax=ax, save=False)
print([t.get_text() for t in ax.get_xticklabels()])

print("== 5 CSV round trip of stimulus ids")
ids = pd.DataFrame(dict(test=["01", "02", "1.0", "1e3"], rating=[0.1, 0.2, 0.3, 0.4], rt=1.0,
                        attribute="quality"))
path = save_results(ids, "mushra", tmp)
back = p.read_results(path, kind="mushra")
print("in memory:", ids.test.tolist(), "| from CSV:", back.test.tolist())
fig, ax = plt.subplots(); p.plot_mushra_mean_ratings(ids, ax=ax, save=False)
a = [t.get_text() for t in ax.get_xticklabels()]
fig, ax = plt.subplots(); p.plot_mushra_mean_ratings(path, ax=ax, save=False)
print("plot labels in memory:", a, "| from CSV:", [t.get_text() for t in ax.get_xticklabels()])
