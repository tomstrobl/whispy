"""Questionnaire repros. Run: conda run -n whispy python <this file>  (from the repo root)."""
import os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import yaml
import pandas as pd
from PyQt6.QtCore import QLocale
from PyQt6.QtTest import QTest
from whispy.ui import Questionnaire, ExperimentHost
from whispy.ui.base import ensure_qapplication
from whispy.utils import read_config, participant_id_from_consent

ensure_qapplication()
BASE = read_config("configs/questionnaires/questionnaire.yml")

def make(questions, **kw):
    cfg = {"ui": dict(BASE["ui"]), "questionnaire": [{"section": "s", "prompt": "S", "questions": questions}]}
    return Questionnaire(questionnaire=cfg, blocking=False, **kw)

def by_id(q):
    return {e.widget.question_id: e.widget for e in q.main._entries}

print("== 1 numeric: typed text against stored answer; locale", QLocale().name())
for typed in ["1,000", "1.000", "1,5", "1.5", "12.345,6", "12,345.6"]:
    q = make([{"question": "n", "prompt": "N", "type": "numeric", "required": True}])
    w = by_id(q)["n"]
    QTest.keyClicks(w.input, typed)
    print(f"  typed {typed!r:11} field shows {w.input.text()!r:11} acceptable={w.input.hasAcceptableInput()} "
          f"answered={w.is_answered()} answer={w.get_answer()!r}")
    q._allow_close = True; q.close()

print("== 2 depends_on a numeric question, value: 2")
q = make([{"question": "n", "prompt": "N", "type": "numeric"},
          {"question": "d", "prompt": "D", "type": "text", "required": True,
           "depends_on": {"question": "n", "value": 2}}])
w = by_id(q)
QTest.keyClicks(w["n"].input, "2")
print("  answer of n:", w["n"].get_answer(), " dependent shown:", w["d"].is_active(), "(expected True)")
q._allow_close = True; q.close()

print("== 3 unknown question type with parent=host")
host = ExperimentHost()
try:
    make([{"question": "x", "prompt": "X", "type": "singel_choice"}], parent=host)
except Exception as err:
    print("  raised:", type(err).__name__, err)
print("  host visible:", host.isVisible(), " host closable (_allow_close):", getattr(host, "_allow_close", None))
host.close(); print("  after host.close(): visible:", host.isVisible())
host._allow_close = True; host.close()

print("== 4 participant id from numeric and CSV round-trip answers")
q = make([{"question": f"pid_{i}", "prompt": "P", "type": "numeric", "required": True} for i in range(1, 5)])
for w_ in by_id(q).values():
    QTest.keyClicks(w_.input, "7")
res = q.get_results()
print("  four numeric pid fields, each typed '7' ->", participant_id_from_consent(res))
q._allow_close = True; q.close()
q = make([{"question": f"pid_{i}", "prompt": "P", "type": "text"} for i in range(1, 5)])
ws = by_id(q)
for k in ("pid_1", "pid_2", "pid_3"):
    QTest.keyClicks(ws[k].input, "A")
res = q.get_results()
print("  pid_4 left empty, in memory ->", participant_id_from_consent(res))
p = os.path.join(tempfile.mkdtemp(), "c.csv"); res.to_csv(p, index=False)
print("  same results after to_csv/read_csv ->", participant_id_from_consent(pd.read_csv(p)))
q._allow_close = True; q.close()

print("== 5 option text with '&'")
q = make([{"question": "m", "prompt": "M", "type": "single_choice", "options": ["R&B", "Rock"]},
          {"question": "d", "prompt": "D", "type": "text", "depends_on": {"question": "m", "value": "R&B"}}])
w = by_id(q); b = w["m"]._buttons[0]; b.click()
print("  stored answer:", w["m"].get_answer(), " shortcut made from it:", b.shortcut().toString())
q._allow_close = True; q.close()

print("== 6 yes/no options (YAML booleans) and 'required' as a string")
cfg = yaml.safe_load("options: [Yes, No, Maybe]\nrequired: 'false'")
q = make([{"question": "c", "prompt": "C", "type": "single_choice", "options": cfg["options"], "required": cfg["required"]}])
w = by_id(q)["c"]
print("  YAML [Yes, No, Maybe] is shown as:", [b.text() for b in w._buttons], " required:'false' ->", w.required)
q._allow_close = True; q.close()
