---
paths:
  - "configs/**"
  - "whispy/utils/config.py"
  - "whispy/utils/_markdown.py"
---

# Configs and loading: lessons learned

Mistakes made once in the YAML configs, `read_config` and `load_design`, one short bullet each: the trap, and what to do instead.
The rules for config keys are in `CLAUDE.md` ("Configuration"); this file is for what went wrong in practice.


- Plain `yaml.safe_load` keeps only the last of two equal keys, so a second `ui:` block hid the first one without a message. `read_config` now refuses duplicates; load every YAML through it, not through `yaml.safe_load`.
