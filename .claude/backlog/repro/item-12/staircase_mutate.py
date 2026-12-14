"""Which deliberate breaks of whispy/staircase.py does the test suite miss?
Run from the root of a scratch checkout (it edits and restores the file):
    conda run -n whispy python .claude/backlog/repro/item-12/staircase_mutate.py
"""
import subprocess
import sys

PATH = "whispy/staircase.py"
MUTANTS = [
    ("stop one reversal late", "len(self._reversals) >= self._max_reversals", "len(self._reversals) > self._max_reversals"),
    ("stop one trial late", "self._trial >= self._max_trials", "self._trial > self._max_trials"),
    ("big step one reversal longer", "len(self._reversals) < self._reversals_for_big_step", "len(self._reversals) <= self._reversals_for_big_step"),
    ("no clamp at the easiest level", "0, min(len(self._levels) - 1, self._index + step_dir * step_size))", "0, self._index + step_dir * step_size)"),
    ("no clamp at the hardest level", "self._index = max(\n                0, min(", "self._index = (\n                min("),
    ("reversal row holds the next index", '"index": presented_index,', '"index": self._index + step_dir,'),
    ("threshold uses the first reversals", "self._reversals[-self._reversals_for_threshold:]", "self._reversals[:self._reversals_for_threshold]"),
    ("threshold of numeric levels is the index mean", "if numeric:", "if False:"),
    ("rt is always 0", "self._rt = time.time() - self._start_time", "self._rt = 0.0"),
    ("rt timer starts at construction only", "        self._start_time = time.time()\n        if self._build_screen is None:", "        self._start_time = getattr(self, '_start_time', time.time())\n        if self._build_screen is None:"),
    ("wrong answers do not reset the correct count", "self._consec_incorrect += 1\n            self._consec_correct = 0", "self._consec_incorrect += 1"),
    ("correct answers do not reset the wrong count", "self._consec_correct += 1\n            self._consec_incorrect = 0", "self._consec_correct += 1"),
    ("count not reset after a step down", "step_dir = -1  # down = lower intensity = harder\n            self._consec_correct = 0", "step_dir = -1"),
    ("progress counts from 0", '"current": self._trial + 1', '"current": self._trial'),
    ("progress total is max_reversals", '"total": self._max_trials}', '"total": self._max_reversals}'),
    ("after_trial gets an empty frame", "after_trial(self.get_results())", "after_trial(self.get_results().iloc[:0])"),
    ("unknown staircase keys accepted", "if unknown:", "if False:"),
    ("simulate ignores p_correct", "rng.random() < float(p_correct[staircase.current_level])", "rng.random() < 0.7"),
    ("simulate default listener starts at 0.98", "lowest = min(1.0 / n_choices + 0.05, 0.98)", "lowest = 0.98"),
    ("reversals_for_threshold not validated", "if int(reversals_for_threshold) < 1:", "if False:"),
    ("n_up, n_down not validated", "if int(n_up) < 1 or int(n_down) < 1:", "if False:"),
    ("step not validated", "if int(step) < 1:", "if False:"),
    ("big_step not validated", "if big_step is not None and int(big_step) < 1:", "if False:"),
    ("max_reversals, max_trials not validated", "if int(max_reversals) < 1 or int(max_trials) < 1:", "if False:"),
    ("empty levels accepted by the constructor", "if not self._levels:", "if False:"),
    ("p_correct range not validated", "        if invalid:", "        if False:"),
]
original = open(PATH, encoding="utf-8").read()
missed = 0
try:
    for name, old, new in MUTANTS:
        assert original.count(old) == 1, (name, original.count(old))
        open(PATH, "w", encoding="utf-8").write(original.replace(old, new))
        run = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "tests"],
            capture_output=True, text=True)
        caught = run.returncode != 0
        missed += not caught
        print(f"{'caught' if caught else 'MISSED':7} {name}", flush=True)
finally:
    open(PATH, "w", encoding="utf-8").write(original)
print(f"{missed} of {len(MUTANTS)} breaks pass the whole suite")
