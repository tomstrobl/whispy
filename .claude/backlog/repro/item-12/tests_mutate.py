"""Mutation check: break one line of whispy/, run the suite, restore.

Run from the repo root: conda run -n whispy python .claude/backlog/repro/item-12/tests_mutate.py
Prints for each mutation whether the suite noticed (KILLED) or not (SURVIVED).
"""
import subprocess, sys
from pathlib import Path

M = [  # (file, old, new, what breaks)
 ("whispy/ui/questionnaire.py",
  "if widget.is_active() and widget.required and not widget.is_answered():",
  "if False:", "Questionnaire: required-answer gate off"),
 ("whispy/ui/questionnaire.py",
  "if widget.is_active() and widget.required and not widget.is_answered():",
  "if widget.required and not widget.is_answered():",
  "Questionnaire: hidden (depends_on) required question blocks Continue"),
 ("whispy/ui/questionnaire.py", "        return self._dependency_active\n",
  "        return True\n", "Questionnaire: is_active always True"),
 ("whispy/ui/abx.py", "if not self._debug and not self._all_played():",
  "if False:", "ABX: played gate off"),
 ("whispy/ui/abx.py", 'return {"A", "B", "X"}.issubset(self._played)',
  'return {"A", "B"}.issubset(self._played)', "ABX: X need not be played"),
 ("whispy/ui/abx.py", "else (self._selected_answer == self._correct),",
  "else (self._selected_answer != self._correct),", "ABX: correct_bool inverted"),
 ("whispy/ui/n_afc.py",
  '"correct_bool": None if correct is None else (self._selected == correct),',
  '"correct_bool": None if correct is None else (self._selected != correct),',
  "NAFC: correct_bool inverted"),
 ("whispy/ui/scale_testing.py", "        return self._played and all(",
  "        return all(", "ScaleTest: stimulus need not be played"),
 ("whispy/ui/scale_testing.py",
  "            answer is not None for answer in self._answers.values())",
  "            True for answer in self._answers.values())",
  "ScaleTest: scales need not be touched"),
 ("whispy/ui/drag_and_drop_mushra.py",
  "if self.drag_area.view.all_tiles_activated_once() or self._debug:",
  "if True:", "MUSHRA: all-tiles gate off"),
 ("whispy/ui/drag_and_drop_mushra.py", 'row["rt"] = self._rt',
  'row["rt"] = None', "MUSHRA: rt not written"),
 ("whispy/ui/drag_and_drop_mushra.py",
  'screen_meta = {k: v for k, v in self.screen.items() if k != "progress"}',
  'screen_meta = dict(self.screen)', "MUSHRA: progress leaks into results"),
]
M += [
 ("whispy/ui/questionnaire.py",
  '"answer": entry.widget.get_answer() if entry.widget.is_active() else None,',
  '"answer": entry.widget.get_answer(),', "Questionnaire: hidden question keeps its answer in the results"),
 ("whispy/ui/questionnaire.py",
  'and _dependency_satisfied(controller.get_answer(), depends_on["values"])',
  'and True', "Questionnaire: depends_on values ignored"),
 ("whispy/runners.py",
  "                after_trial(results)\n    except BaseException as error:",
  "                pass\n    except BaseException as error:", "runners: after_trial never called (_run_screens)"),
 ("whispy/runners.py",
  "        _close_window(host)\n        _attach_partial_results(error, results)",
  "        _attach_partial_results(error, results)", "runners: window left open after an error (_run_screens)"),
 ("whispy/runners.py",
  "        _attach_partial_results(error, results)\n", "", "runners: no partial_results"),
 ("whispy/runners.py", "    except BaseException as error:",
  "    except Exception as error:", "runners: kernel interrupt leaves the window open (_run_screens)"),
 ("whispy/runners.py",
  "    except BaseException:\n        # do not leave a fullscreen window that nobody can close\n        _close_window(host)\n        raise\n    if own_host:\n        _close_window(host)\n    return results",
  "    except Exception:\n        _close_window(host)\n        raise\n    if own_host:\n        _close_window(host)\n    return results",
  "runners: kernel interrupt leaves the window open (run_staircase)"),
 ("whispy/runners.py",
  "        raise\n    if own_host:\n        _close_window(host)\n    return results",
  "        raise\n    _close_window(host)\n    return results", "runners: run_staircase closes a parent after a good run"),
 ("whispy/runners.py", "        if screen.get('block_changed'):",
  "        if True:", "runners: block message before every MUSHRA screen"),
 ("whispy/screens.py", "    if experiment.get('shuffle_trials', True):",
  "    if experiment.get('shuffle_trials', False):", "screens: ABX shuffle_trials default off"),
 ("whispy/screens.py", "rng = random.Random(experiment.get('seed', 0))",
  "rng = random.Random(experiment.get('seed', None))", "screens: ABX default seed random"),
 ("whispy/utils/results.py", "        os.replace(tmp, self.path)",
  "        results.to_csv(self.path, index=False)", "results: autosave not atomic, .tmp file left behind"),
 ("whispy/utils/results.py", "        self.path.touch()\n", "        pass\n", "results: autosaver does not reserve its path"),
 ("whispy/utils/results.py", "    while path.exists():", "    while False:", "results: existing file overwritten"),
 ("whispy/utils/results.py", "        if value is None or str(value).strip() == \"\":",
  "        if value is None:", "results: blank pid field gives an id"),
 ("whispy/utils/plotting.py", "            lower, upper = wilson_interval(p, n, ci)",
  "            lower, upper = 0.0, 1.0", "plotting: ABX interval not Wilson"),
 ("whispy/ui/n_afc.py", "            random.shuffle(choices)", "            pass", "NAFC: buttons not shuffled"),
]
only = sys.argv[1:]
for i, (f, old, new, what) in enumerate(M):
    if only and str(i) not in only:
        continue
    p = Path(f); src = p.read_text(encoding="utf-8")
    if src.count(old) != 1:
        print(f"{i:2} SKIP ({src.count(old)} matches) {what}"); continue
    p.write_text(src.replace(old, new), encoding="utf-8")
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider"],
                           capture_output=True, text=True)
    finally:
        p.write_text(src, encoding="utf-8")
    tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-200:]
    print(f"{i:2} {'KILLED  ' if r.returncode else 'SURVIVED'} {what} | {tail}", flush=True)
