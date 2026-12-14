"""Mutation check: break one line of whispy/, run the suite, restore.

Run from the repo root: conda run -n whispy python .claude/backlog/repro/item-12/tests_mutate_2.py
Prints for each mutation whether the suite noticed (KILLED) or not (SURVIVED).
"""
import subprocess, sys
from pathlib import Path

M = [  # pass 2: what pass 1 did not look at
 ("whispy/runners.py",
  "    except BaseException:\n        # do not leave a fullscreen window that nobody can close\n        _close_window(host)\n        raise\n    if own_host:\n        _close_window(host)\n    return results",
  "    except BaseException:\n        # do not leave a fullscreen window that nobody can close\n        _close_window(host)\n        raise\n    _close_window(host)\n    return results",
  "runners: run_staircase closes a parent after a good run"),
 ("whispy/ui/scale_testing.py", '                "rt": rt,', '                "rt": None,', "ScaleTest: rt not written"),
 ("whispy/ui/scale_testing.py", '                "stimulus": self._stimulus,', '                "stimulus": None,', "ScaleTest: stimulus not written"),
 ("whispy/ui/scale_testing.py", '                "scale_max": spec.maximum,', '                "scale_max": spec.minimum,', "ScaleTest: scale_max is scale_min"),
 ("whispy/utils/stimuli_checks.py", "self.peak >= 1", "self.peak > 1", "stimuli: a peak of exactly 1 does not clip"),
 ("whispy/utils/stimuli_checks.py", "        if strict:", "        if False:", "stimuli: strict does not raise"),
 ("whispy/ui/n_afc.py", "if not self._debug and not self._all_listened():", "if False:", "NAFC: every-interval-heard gate off"),
 ("whispy/screens.py", "        screen['reference'] = _plain(scheduled['reference'])\n", "", "mushra_screens: reference not made plain"),
 ("whispy/screens.py", "            stimulus = _plain(stimulus)\n", "", "scale_test_screens: stimulus not made plain"),
 ("whispy/screens.py", "                'section_name': section_screen['section_name'],", "                'section_name': section_screen['block_name'],", "scale_test_screens: section_name is block_name"),
]
M += [
 ("whispy/screens.py", "    if n_choices < 2:", "    if n_choices < 1:", "staircase_screen: n_choices of 1 accepted"),
 ("whispy/screens.py", "(cfg.get('test') or {}).get('n_choices', 3))\n    if", "(cfg.get('test') or {}).get('n_choices', 2))\n    if", "staircase_screen: default n_choices 2"),
 ("whispy/screens.py", "        'section_name': trial.get('section_name', 'N-AFC'),", "        'section_name': 'N-AFC',", "staircase_screen: trial.section_name ignored"),
 ("whispy/staircase.py", "    rng = random.Random(seed)\n    # `current_level`", "    rng = random.Random()\n    # `current_level`", "simulate_staircase: seed ignored"),
 ("whispy/staircase.py", "            if not 0 <= float(p_correct[level]) <= 1}", "            if not 0 <= float(p_correct[level])}", "simulate_staircase: p_correct above 1 accepted"),
 ("whispy/utils/config.py", '    with open(file, "r", encoding="utf-8") as f:', '    with open(file, "r", encoding="cp1252") as f:', "read_config: not UTF-8"),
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
