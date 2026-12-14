"""Mixed id types (numbers and a name) in one MUSHRA section, end to end.

Run from the repo root:
    conda run -n whispy python .claude/backlog/repro/item-12/scheduler_mixed_ids_e2e.py

Uses the shipped MUSHRA config and demo WAVs; only stimulus 4 is renamed to
`anchor`. sounddevice.play is replaced so nothing sounds.
"""
import copy
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.getcwd())

import sounddevice  # noqa: E402

import whispy  # noqa: E402
from whispy.interfaces import build_stimuli_handler  # noqa: E402
from whispy.ui import DragAndDropMUSHRA  # noqa: E402
from whispy.utils import check_stimuli, read_config  # noqa: E402

played = []
sounddevice.play = lambda *a, **k: played.append(1)
sounddevice.stop = lambda *a, **k: None

base = read_config("configs/drag_and_drop_mushra.yml")
base["SoundDevice"]["anchor"] = base["SoundDevice"].pop(4)
section = base["experiment"][0]["block"][1]["section"]
section["test"] = [2, 3, "anchor"]
base["experiment"] = [{"block": base["experiment"][0]["block"][:2]}]
stimuli_dir = "examples/demo_stimuli/mushra"

print("pre-flight:", check_stimuli(copy.deepcopy(base), stimuli_dir, strict=True))
handler = build_stimuli_handler(copy.deepcopy(base), stimuli_dir)

for randomize in (False, True):
    screens = whispy.mushra_screens(
        copy.deepcopy(base), randomize_conditions=randomize, random_seed=1)
    screen = screens[0]
    ui = DragAndDropMUSHRA(screen=screen, stimuli_handler=handler,
                           drag_and_drop_mushra=copy.deepcopy(base),
                           blocking=False, debug=True)
    silent = []
    for tile in ["R"] + [str(i + 1) for i in range(len(screen["test"]))]:
        before = len(played)
        try:
            ui._on_tile_activated(tile)
        except Exception as error:  # noqa: BLE001
            silent.append(f"tile {tile}: {type(error).__name__}: {error}")
        assert len(played) == before + 1 or silent
    ui._on_continue_clicked()
    rows = ui.get_results(None)
    print(f"randomize_conditions={randomize}: test={screen['test']!r}")
    print(f"  tiles that play nothing: {len(silent)} of "
          f"{len(screen['test']) + 1} {silent}")
    print(f"  ids in the results: {rows['test'].tolist()!r}")
    ui._allow_close = True
    ui.close()
