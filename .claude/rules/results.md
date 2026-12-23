---
paths:
  - "whispy/utils/results.py"
  - "whispy/utils/plotting.py"
  - "whispy/utils/summaries.py"
  - "tests/test_results.py"
  - "tests/test_plotting.py"
  - "tests/test_summaries.py"
---

# Results and plots: lessons learned

Mistakes made once in saving results and plotting them, one short bullet each: the trap, and what to do instead.
The contracts are in `CLAUDE.md` ("Results and plots", "Result shapes"); this file is for what went wrong in practice.

- A 4-digit participant id (`0412`, from four one-digit `pid_*` answers) gives a file name of exactly the fallback shape, so no file-name pattern can tell them apart: `_next_number` takes the smallest free number, never the highest plus one, and matches only `<name>_<NNNN>_<YYYYMMDD>_<HHMMSS>[_<n>].csv`.
- `.astype(bool)` on a correctness column read from a CSV counts every non-empty text (`WAHR`, `no`) and the ABX letters `A`/`B` as true. Map it through `_parse_bool` / `_correctness` in `whispy/utils/summaries.py`, which refuse an unknown value.
- MUSHRA results are long form, so `rt` repeats on every stimulus row of a screen: a statistic per screen (RT box, rolling RT) must first keep one row per (`block`, `section`, `trial_id`), or a screen with more stimuli weighs more. The rating plots keep all rows.
- A repro script run as `python path/to/script.py` imports the main checkout's `whispy` (the script's folder, not the working directory, comes first on the import path): in a worktree run it with `PYTHONPATH=<worktree>`, or the fix looks like it did nothing.
- `pd.read_csv` changes ids: `01` and `1.0` both become 1, and `NA` or `None` become missing. Read a results file only through `_load`, and check a plot from the CSV against the plot from the DataFrame.
