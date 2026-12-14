"""Break the UI shell on purpose, one line at a time, and run the test suite.

Run from the repo root with any Python 3 (it starts pytest through conda):

    python3 .claude/backlog/repro/item-12/ui_shell_mutate.py

It EDITS whispy/ui/base.py, experiment_host.py and info_window.py and restores
each with `git checkout --` after its test run, so it refuses to start when
one of them has uncommitted changes. A line "548 passed" means that no test
noticed the break.
"""
import subprocess, sys
from pathlib import Path
W = Path(__file__).resolve().parents[4]
dirty = subprocess.run(["git", "status", "--porcelain", "whispy/ui"], cwd=W,
                       capture_output=True, text=True).stdout.strip()
if dirty:
    sys.exit("uncommitted changes in whispy/ui, not started:\n" + dirty)
M = [
 ("M1 close guard removed", "whispy/ui/base.py", "        if not self._allow_close:\n            event.ignore()", "        if False:\n            event.ignore()"),
 ("M2 visible host no longer keeps its screen", "whispy/ui/base.py", "        if self._host.isVisible():\n            # Call QWidget", "        if False:\n            # Call QWidget"),
 ("M3 closeEvent does not quit the child loop", "whispy/ui/base.py", "            self._active_child_loop.quit()", "            pass"),
 ("M4 screen index ignored", "whispy/ui/base.py", "            return screens[setting]", "            return primary"),
 ("M5 window not moved to target screen", "whispy/ui/base.py", "        self._move_host_to_screen(screen)\n\n        if fullscreen:", "        if fullscreen:"),
 ("M6 host close button not disabled", "whispy/ui/experiment_host.py", "            self.disable_close_button()", "            pass"),
 ("M7 screen name match ignored", "whispy/ui/base.py", "                if screen.name().lower() == lowered:\n                    return screen", "                if screen.name().lower() == lowered:\n                    return primary"),
 ("M8 unblock does nothing", "whispy/ui/base.py", "            self._wait_loop.quit()\n\n    def _stop", "            pass\n\n    def _stop"),
 ("M9 wait_until_closed never blocks", "whispy/ui/base.py", "        self._wait_loop.exec()", "        pass"),
 ("M10 popup not kept alive", "whispy/ui/info_window.py", "            _orphaned_windows.append(self)", "            pass"),
 ("M11 popup Continue does not close", "whispy/ui/info_window.py", "            self._allow_close = True\n            QMainWindow.close(self)\n            return", "            return"),
 ("M12 fullscreen ignored by host", "whispy/ui/base.py", "            width, height = self._target_screen_size()\n            return width, height, True", "            return 1000, 700, False"),
]
for name, f, old, new in M:
    p = W / f
    src = p.read_text()
    assert src.count(old) == 1, name
    p.write_text(src.replace(old, new))
    try:
        r = subprocess.run(["conda","run","-n","whispy","python","-m","pytest","-q","-x","-p","no:cacheprovider"], cwd=W, capture_output=True, text=True, timeout=120)
        tail = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-200:]
    except subprocess.TimeoutExpired:
        tail = "TIMEOUT (hang)"
    finally:
        subprocess.run(["git","checkout","--",f], cwd=W)
    print(f"{name}: {tail}", flush=True)
