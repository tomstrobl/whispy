"""A2, A4, A5, A6 and B1 of backlog item 14, one line of output each.
Run from the repo root: conda run -n whispy python .claude/backlog/repro/item-14/checks.py
Offscreen Qt; sounddevice.play is replaced, so no sound is played."""
import contextlib
import copy
import io
import os
import sys
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.getcwd())
import pandas as pd
import sounddevice as sd

import whispy
from whispy.interfaces import build_stimuli_handler
from whispy.ui import ABX, DragAndDropMUSHRA
from whispy.utils import check_stimuli, read_config, save_results


def quiet(function, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*args, **kwargs)


# A2: a staircase that was stopped, then run again with the same object
staircase = whispy.Staircase.from_config("configs/staircase_n_afc.yml")
shown = []


def stop_in_trial_6(screen):
    if len(shown) == 5:
        raise RuntimeError("stopped")
    shown.append(1)
    return True


try:
    staircase.run(stop_in_trial_6)
except RuntimeError:
    pass
finished = whispy.simulate_staircase("configs/staircase_n_afc.yml")
for label, used in (("second run after a stop", staircase),
                    ("run of a finished staircase", finished)):
    shown.clear()
    try:
        used.run(lambda screen: bool(shown.append(1)) or len(shown) % 3 > 0)
        outcome = "no error"
    except RuntimeError as error:    # since the fix: refused
        outcome = f"refused: {str(error)[:45]}..."
    print(f"A2 {label}: {len(shown)} trials shown, "
          f"{len(used.get_results())} rows, {outcome}")

# A4: the sound device refuses every sound


def refuse(*args, **kwargs):
    raise sd.PortAudioError("Invalid number of channels")


sd.play, sd.stop = refuse, lambda *args, **kwargs: None
handler = build_stimuli_handler("configs/abx.yml", "examples/demo_stimuli/abx", loop=False)
output = io.StringIO()
with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
    window = ABX(screen=whispy.abx_screens("configs/abx.yml")[0],
                 stimuli_handler=handler, abx_config="configs/abx.yml", blocking=False)
    for name in ("A", "B", "X"):
        window._on_play_clicked(name)
    window._on_answer_clicked("A")
    window._on_submit_clicked()
print(f"A4 every play failed: submitted {window.released}, "
      f"rows {len(window.get_results())}, output {output.getvalue()!r}")

# A5: an attribute that is not defined
config = copy.deepcopy(read_config("configs/drag_and_drop_mushra.yml"))
config["experiment"][0]["block"][1]["section"]["attribute"] = "diference"
stimuli = "examples/demo_stimuli/mushra"
passed = quiet(check_stimuli, config, stimuli, strict=True)
try:
    screens = whispy.mushra_screens(config)
    bad = next(screen for screen in screens if screen["attribute"] == "diference")
    DragAndDropMUSHRA(screen=bad, stimuli_handler=handler,
                      drag_and_drop_mushra=config, blocking=False)
    print("A5 the screen opened")
except ValueError as error:
    print(f"A5 pre-flight {passed}, refused before a window: {error}")
except KeyError as error:
    print(f"A5 pre-flight {passed}, {len(screens)} screens built, then KeyError {error}")

# A6: letters that the participant id window accepts
folder = tempfile.mkdtemp()
names = [quiet(save_results, pd.DataFrame({"a": [1]}), "abx", folder, participant_id=i).name
         for i in ("ÖPo1", "ÜPo1", "HÖo1")]
print("A6 file names for ÖPo1, ÜPo1, HÖo1:", names)

# B1: block_name is called optional
config = copy.deepcopy(read_config("configs/drag_and_drop_mushra.yml"))
del config["experiment"][0]["block"][0]
try:
    whispy.mushra_screens(config)
    print("B1 built")
except Exception as error:
    print(f"B1 no block_name: {type(error).__name__}: {error}")
