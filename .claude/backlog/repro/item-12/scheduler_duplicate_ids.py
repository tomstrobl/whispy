"""A stimulus id that the scheduler puts on one MUSHRA screen twice.

Run from the repo root:
    conda run -n whispy python .claude/backlog/repro/item-12/scheduler_duplicate_ids.py

Case 1: `test: [2, 3, 2]` (a repeated stimulus, e.g. for a consistency check).
Case 2: `reference: 1, test: [1, 2, 3]` (a hidden reference).
Every tile is moved to its own x position, then the results are read.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.getcwd())

import whispy  # noqa: E402
from whispy.ui import DragAndDropMUSHRA  # noqa: E402
from whispy.utils import read_config  # noqa: E402


class Handler:
    def play(self, stimulus):
        pass

    def stop(self, stimulus=None):
        pass


for reference, test in ((1, [2, 3, 2]), (1, [1, 2, 3])):
    cfg = read_config("configs/drag_and_drop_mushra.yml")
    block = cfg["experiment"][0]["block"][:2]
    block[1]["section"].update(reference=reference, test=test)
    cfg["experiment"] = [{"block": block}]
    screen = whispy.mushra_screens(cfg, randomize_conditions=False)[0]
    ui = DragAndDropMUSHRA(screen=screen, stimuli_handler=Handler(),
                           drag_and_drop_mushra=cfg, blocking=False, debug=True)
    view = ui.drag_area.view
    names = [n for n in view._tiles if n != view._neutral_tile_name]
    rect = view._scene.sceneRect()
    for i, name in enumerate(names):
        tile = view._tiles[name]
        tile.setPos(rect.left() + rect.width() * (i + 1) / (len(names) + 2),
                    tile.y())
    raw = view.get_values()
    ui._on_continue_clicked()
    rows = ui.get_results(None)
    print(f"reference={reference} test={test}")
    print("  tile -> position value:",
          {k: round(v, 3) for k, v in raw.items()})
    print("  results rows (test, rating):",
          [(t, round(r, 3)) for t, r in zip(rows["test"], rows["rating"])])
    ui._allow_close = True
    ui.close()
