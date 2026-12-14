"""A whole ABX trial with output: osc where no message can be sent.
conda run -n whispy python .claude/backlog/repro/item-12/audio_osc_ui.py
Nothing is sent: the UDP client is replaced by a recorder that builds the
datagram with python-osc (as the real client does) and keeps it.
"""
import os, io, contextlib
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import yaml
from pythonosc.osc_message_builder import OscMessageBuilder
import whispy
import whispy.interfaces.stimuli_handlers as sh
from whispy.interfaces import build_stimuli_handler
from whispy.utils import check_stimuli
from whispy.ui import ABX
from whispy.ui.base import ensure_qapplication

sent = []


class Recorder:
    def __init__(self, ip, port): pass
    def send_message(self, address, args):
        b = OscMessageBuilder(address=address)   # same steps as SimpleUDPClient
        for a in args:
            b.add_arg(a)
        sent.append((address, args, b.build().dgram))
sh.SimpleUDPClient = Recorder

CASES = {
    "control (ids and args well formed)": """
output: osc
OSCHandler: {stimuli: {s1: {address: /play, args: [1]}, s2: {address: /play, args: [2]}}}
pairs: [{a: s1, b: s2}]
""",
    "args: 1 (scalar, not a list)": """
output: osc
OSCHandler: {stimuli: {s1: {address: /play, args: 1}, s2: {address: /play, args: 2}}}
pairs: [{a: s1, b: s2}]
""",
    "args: left (a string)": """
output: osc
OSCHandler: {stimuli: {s1: {address: /play, args: left}, s2: {address: /play, args: right}}}
pairs: [{a: s1, b: s2}]
""",
    "address: 1 (a number)": """
output: osc
OSCHandler: {stimuli: {s1: {address: 1}, s2: {address: 2}}}
pairs: [{a: s1, b: s2}]
""",
    "ids quoted under OSCHandler, plain numbers in pairs": """
output: osc
OSCHandler: {stimuli: {"1": {address: /play, args: [1]}, "2": {address: /play, args: [2]}}}
pairs: [{a: 1, b: 2}]
""",
}
ensure_qapplication()
for label, text in CASES.items():
    cfg = yaml.safe_load(text)
    cfg["trial"] = {"task": "Which matches X?"}
    cfg["experiment"] = {"repetitions": 1}
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            ready = check_stimuli(cfg, strict=True)
        except Exception as e:
            ready = f"raised {e}"
    try:
        handler = build_stimuli_handler(cfg)
    except Exception as e:
        print(f"{label}\n  check_stimuli -> {ready}; build raised {type(e).__name__}: {e}")
        continue
    screen = whispy.abx_screens(cfg)[0]
    sent.clear()
    ui = ABX(screen=screen, abx_config=cfg, stimuli_handler=handler, blocking=False)
    for b in ("A", "B", "X"):
        ui._on_play_clicked(b)
    ui._on_answer_clicked("A")
    ui._on_submit_clicked()
    rows = ui.get_results()
    print(f"{label}\n  check_stimuli(strict) -> {ready}; handler built; 3 play clicks -> "
          f"{len(sent)} OSC messages {[(a, g) for a, g, _ in sent]}; "
          f"gate passed and result rows = {len(rows)}, correct_bool = {rows['correct_bool'].tolist()}")
    ui._remove_key_handling()
