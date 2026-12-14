"""Keys written with an empty value (YAML null) in the OSC block.
conda run -n whispy python .claude/backlog/repro/item-12/audio_null_keys.py
The UDP client is replaced; nothing is sent."""
import yaml
import whispy.interfaces.stimuli_handlers as sh
from whispy.interfaces import build_stimuli_handler


class Fake:
    def __init__(self, ip, port): self.ip, self.port = ip, port
    def send_message(self, *a): pass
sh.SimpleUDPClient = Fake

for line in ("ip:", "port:", "stop_args:", "stimuli:", "stop_address:"):
    cfg = yaml.safe_load(f"output: osc\nOSCHandler:\n  stimuli: {{s: {{address: /p}}}}\n  {line}\n")
    try:
        h = build_stimuli_handler(cfg)
        print(f"{line:14} -> built, client target = ({h._client.ip!r}, {h._client.port!r})")
    except Exception as e:
        print(f"{line:14} -> {type(e).__name__}: {e}")
for text in ("output:\nOSCHandler: {stimuli: {s: {address: /p}}}\n", "output: osc\nOSCHandler:\n"):
    try:
        print(repr(text), "->", type(build_stimuli_handler(yaml.safe_load(text))).__name__)
    except Exception as e:
        print(repr(text), f"-> {type(e).__name__}: {e}")
