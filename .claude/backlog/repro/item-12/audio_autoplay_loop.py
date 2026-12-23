"""N-AFC autoplay with a looping SoundDevice: is there silence in the gap?
Run from the repo root: conda run -n whispy python .claude/backlog/repro/item-12/audio_autoplay_loop.py
No sound is played: sounddevice.play/stop are replaced with recorders."""
import os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import numpy as np, soundfile as sf, sounddevice as sd, yaml
calls = []
sd.play = lambda data, *a, **k: calls.append(("play", len(data), k.get("loop")))
sd.stop = lambda *a, **k: calls.append(("stop",))
from whispy.interfaces import SoundDevice
from whispy.ui import NAFC
from whispy.utils import read_config

tmp = tempfile.mkdtemp()
for name in ("ref", "proc"):
    sf.write(os.path.join(tmp, name + ".wav"), 0.1 * np.ones(22050), 44100)  # 0.5 s
stim = {"SoundDevice": {"ref": {"file": "ref.wav"}, "proc": {"file": "proc.wav"}}}
cfg = read_config("configs/staircase_n_afc.yml")
cfg["test"]["autoplay"] = True
cfg["test"]["autoplay_gap"] = 0.3
cfg["ui"] = dict(cfg.get("ui") or {}, window_size=[800, 600])
path = os.path.join(tmp, "n_afc.yml")
yaml.safe_dump(cfg, open(path, "w"))
for loop in (False, True):
    calls.clear()
    handler = SoundDevice(stim, tmp, loop=loop)
    nafc = NAFC(screen={"test": ["ref", "proc", "ref"], "correct": "proc"},
                stimuli_handler=handler, n_afc_config=path, blocking=False)
    nafc._autoplay_timer.stop()
    for i in range(4):
        before = len(calls)
        nafc._on_autoplay_timeout()
        nafc_iv = nafc._autoplay_timer.interval() if nafc._autoplay_timer.isActive() else None
        nafc._autoplay_timer.stop()
        print(f"loop={loop} timeout {i + 1}: sd calls {calls[before:]}, next timeout in {nafc_iv} ms")
    nafc._allow_close = True
    nafc.close()
