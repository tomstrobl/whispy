"""Backlog item 15, A2 and B1. Run from the repo root:
conda run -n whispy python .claude/backlog/repro/item-15/defects.py  (offscreen, no sound)"""
import os,sys,tempfile
os.environ["QT_QPA_PLATFORM"]="offscreen"; sys.path[:0]=[os.getcwd(),os.getcwd()+"/tests"]
import whispy
from PyQt6.QtWidgets import QApplication
from conftest import StubHandler
from whispy.ui import ExperimentHost, InfoWindow
from whispy.utils import ResultsAutosaver
host=ExperimentHost(); InfoWindow("welcome",parent=host,blocking=False)
host=ExperimentHost(); InfoWindow("welcome",parent=host,blocking=False)
host.close(); QApplication.processEvents()
print("a: visible windows after the welcome cell twice and one host.close():",
      [type(w).__name__ for w in QApplication.topLevelWidgets() if w.isVisible()])
sc=whispy.simulate_staircase("configs/staircase_n_afc.yml"); d=tempfile.mkdtemp()
saver=ResultsAutosaver("staircase",results_dir=d)
try: whispy.run_staircase(sc,StubHandler([]),"configs/staircase_n_afc.yml",after_trial=saver.save)
except RuntimeError as e: print("c: refused;", [(f,os.path.getsize(os.path.join(d,f))) for f in os.listdir(d)])
