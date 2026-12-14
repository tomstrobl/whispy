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
