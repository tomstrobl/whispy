---
paths:
  - "whispy/ui/**"
  - "tests/test_experiment_host.py"
  - "tests/test_playback_stop.py"
---

# UI: lessons learned

Mistakes made once in the Qt windows, one short bullet each: the trap, and what to do instead.
The patterns that must hold are in `CLAUDE.md` ("Qt patterns that must hold"); this file is for what went wrong in practice.

- A test that builds two live trials sends its keys to the newer one, since each trial installs an application-level filter in `__init__`. For a comparison instance, call `_remove_key_handling()` right after it is built.
- `ABX` shuffles which stimulus is A (`test.shuffle_ab`): assert against `abx._a`, `abx._b` and `abx._correct`, not against the screen's `a` and `b`.
- A fixed-size content box plus a fixed spacer in the central widget's layout sets a minimum height. If it is more than the screen height, a standalone window cuts the bottom and a shared `ExperimentHost` grows and leaves fullscreen. Take every vertical offset from `_BaseUIWindow._resolve_vertical_offsets()`, and check `centralWidget().minimumSizeHint().height()` against the screen height (`tests/test_fullscreen_fit.py`).
- The offscreen platform with `configfile=` lists its screens sorted by name, not in the file's order, and the first one is primary. Pick simulated screen names whose sorted order is the order you mean (`tests/test_screen_selection.py`).
- A dict keyed by stimulus or question id merges two entries with the same id, and one answer silently overwrites the other. Key per-screen answers by tile or position (MUSHRA tile `"1"` is `screen["test"][0]`), and refuse an id that must be unique at load time.
- Qt's Markdown reader turns each hand line break into a paragraph with a margin, so a wrapped line is closer to the next than a hand-broken one (19 vs 28 px at 14 pt). Show such text through `_markdown_document()` in `ui/base.py`, and compare rendered line tops (`tests/test_info_window.py`), not only heights.
- `wait_until_closed()` also returns when the window was closed or was never visible, so its return is not a submit. Check `window.released` (set only by `unblock()`) before reading `get_results()` as the participant's answer.
- Python handles a signal only when it runs bytecode, and PyQt drops an exception raised in a callback, so a `KeyboardInterrupt` never leaves a bare `QEventLoop.exec()`. Block only through `wait_until_closed()`, and test an interrupt with a real signal in a subprocess (`tests/test_interrupt.py`): an exception raised by a fake trial skips the wait and proves nothing.
- A popup (`InfoWindow`) is a top-level window of its own: without `screen_of=<the opening window>` it opens on the `design.yml` screen, not on the test window's monitor. Pass `screen_of=self` for every popup a test window opens; check placement with two simulated monitors (`tests/test_popup_screen.py`), since the suite's own process has one screen.
- Releasing a MUSHRA tile clamps it onto the scale, so a click alone moves a staged tile to the minimum line: a tile's position cannot tell a rating from a tile that was only listened to. Track what the participant did (`_placed_once`, set on a release after a move or a double-click), and drive it in tests with `drag_tile()` from `conftest.py`.
- Closing a window drops the last reference to it easily, and Qt still sends it focus events; a Python event filter can start the garbage collector in the middle of them, which is a segmentation fault that appears once in many runs. Let `closeEvent` keep it (`_recently_closed`), and make such a crash repeatable by calling `gc.collect()` in the event filter on focus events.
- The content of an `InfoWindow` is a few pixels lower than its window on macOS: give the window itself a background color, and check rendered edge pixels under a dark palette (`tests/test_popup.py`).
- Qt sends a key to the native window (`windowHandle()`) first and then to the widget with the focus, and an application filter sees both. A filter that asks which window gets the key must accept both, and a test must send to both (`tests/test_popup.py`).
- `QLineEdit` ignores Enter after `returnPressed`, so the same press goes on to its parents and passes a filter that was installed during it. Do not let a new popup close on an Enter that goes to the test window of a UI with text fields.
- `lastWindowClosed` is not emitted outside `app.exec()`: test "the application does not end" inside a real `app.exec()`.
