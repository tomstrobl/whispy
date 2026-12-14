"""Staircase plot with descriptive (string) level ids. Run from the repo root."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from whispy import Staircase
from whispy.utils import Plotting

levels = ["diff_1dB", "diff_2dB", "diff_4dB", "diff_8dB"]  # hardest -> easiest
sc = Staircase(levels=levels, start_index=2, n_down=2, n_up=1,
               max_reversals=6, max_trials=40,
               build_screen=lambda level: {"level": level})
answers = [True, True, True, True, False, False, False, True, True,
           True, True, False, True, True, False, False, True, True, True, True]
for a in answers:
    if sc.finished:
        break
    sc.next_screen()
    sc.update(a)
df = sc.get_results()
print("level_index per trial:", df["level_index"].tolist())
thr = sc.threshold()
print("threshold():", thr)
fig, ax = plt.subplots()
Plotting().plot_staircase(df, threshold=thr, ax=ax, save=False)
fig.canvas.draw()
ticks = [t.get_text() for t in ax.get_yticklabels()]
print("y axis, bottom to top:", ticks)
print("expected, bottom to top:", levels)
y = thr
print("threshold line at y =", y, "-> nearest axis label:", ticks[int(round(y))],
      "| level at that index:", levels[int(round(thr))])
