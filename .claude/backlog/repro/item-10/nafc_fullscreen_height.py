"""Show that the N-AFC content is taller than a 1920 x 1080 fullscreen window.

Run from the repo root:

    conda run -n whispy python .claude/backlog/repro/item-10/nafc_fullscreen_height.py

It simulates a 1920 x 1080 monitor with the offscreen Qt platform, shows the
first trial of configs/staircase_n_afc.yml inside an ExperimentHost (as the
full experiment and whispy.run_staircase do) and prints the sizes.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tests"))

screens = {"screens": [{
    "name": "fhd", "x": 0, "y": 0, "width": 1920, "height": 1080,
    "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1}]}
config_file = Path(tempfile.mkdtemp()) / "screens.json"
config_file.write_text(json.dumps(screens))
os.environ["QT_QPA_PLATFORM"] = f"offscreen:configfile={config_file}"

from PyQt6.QtWidgets import QApplication  # noqa: E402

import whispy  # noqa: E402
from conftest import StubHandler  # noqa: E402
from whispy.ui import NAFC, ExperimentHost  # noqa: E402
from whispy.utils import read_config  # noqa: E402

path = str(REPO / "configs" / "staircase_n_afc.yml")
cfg = read_config(path)
host = ExperimentHost(design=cfg.get("ui"))
QApplication.processEvents()
print("host before the trial :", host.width(), "x", host.height(),
      "| fullscreen:", host.isFullScreen())
NAFC(screen=whispy.Staircase.from_config(cfg).next_screen(),
     stimuli_handler=StubHandler(list(cfg["SoundDevice"])),
     n_afc_config=cfg, blocking=False, parent=host)
for _ in range(5):
    QApplication.processEvents()
print("content minimum height:", host.centralWidget().minimumSizeHint().height())
print("host with the trial   :", host.width(), "x", host.height(),
      "| fullscreen:", host.isFullScreen())
host.close()
