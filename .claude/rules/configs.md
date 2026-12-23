---
paths:
  - "configs/**"
  - "whispy/utils/config.py"
  - "whispy/utils/config_checks.py"
  - "whispy/checks.py"
  - "whispy/utils/_markdown.py"
---

# Configs and loading: lessons learned

Mistakes made once in the YAML configs, `read_config` and `load_design`, one short bullet each: the trap, and what to do instead.
The rules for config keys are in `CLAUDE.md` ("Configuration"); this file is for what went wrong in practice.


- Plain `yaml.safe_load` keeps only the last of two equal keys, so a second `ui:` block hid the first one without a message. `read_config` now refuses duplicates; load every YAML through it, not through `yaml.safe_load`.
- A misspelled key fell back to its default without a message (`repetition: 8` gave 1 repetition). Every key now has an entry in `whispy/utils/config_checks.py`; add the new key there in the same change as the code that reads it.
- An empty block (`test:` with nothing below it) is `None`, not `{}`: `cfg.get("test", {})` returns `None` and the next `.get` raises. Write `cfg.get("test") or {}`.
- A comment promised a `_default` key and an optional `block_name` that the code did not have. Run the example in a config comment before you write it.
