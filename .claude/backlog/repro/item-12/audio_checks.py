"""Repro for the audio beat. Run from the repo root:
conda run -n whispy python .claude/backlog/repro/item-12/audio_checks.py <section|all>
Never plays sound and never sends OSC: sounddevice and the UDP client are replaced.
"""
import io, sys, tempfile, contextlib, traceback
from pathlib import Path
import numpy as np
import soundfile as sf
import sounddevice as sd
import whispy.interfaces.stimuli_handlers as sh
from whispy.interfaces import SoundDevice, OSCHandler, build_stimuli_handler
from whispy.utils import check_stimuli

played = []
sd.play = lambda data, samplerate=None, **kw: played.append(
    (data.shape, samplerate if samplerate is not None else sd.default.samplerate, kw))
sd.stop = lambda *a, **k: None


class FakeClient:
    sent = []
    def __init__(self, ip, port): self.ip, self.port = ip, port
    def send_message(self, address, args): FakeClient.sent.append((address, args))
sh.SimpleUDPClient = FakeClient

tmp = Path(tempfile.mkdtemp())


def wav(name, data, fs=44100, subtype="FLOAT"):
    sf.write(tmp / name, np.asarray(data, dtype=float), fs, subtype=subtype)
    return name


def attempt(label, fn):
    try:
        out = fn()
        print(f"  {label}: OK -> {out!r}")
        return out
    except Exception as e:
        print(f"  {label}: {type(e).__name__}: {str(e)[:200]}")


def quiet_check(cfg, **kw):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            return check_stimuli(cfg, tmp, **kw)
        except Exception as e:
            return f"{type(e).__name__}: {str(e)[:150]}"


def rates():
    """Two handlers with different sampling rates in one kernel."""
    a = wav("a44.wav", 0.1 * np.ones(44100), 44100)
    b = wav("b48.wav", 0.1 * np.ones(48000), 48000)
    h1 = SoundDevice({"SoundDevice": {"x": {"file": a}}}, tmp, loop=False)
    print("  after h1: sd.default.samplerate =", sd.default.samplerate)
    h2 = SoundDevice({"SoundDevice": {"y": {"file": b}}}, tmp, loop=False)
    print("  after h2: sd.default.samplerate =", sd.default.samplerate)
    played.clear(); h1.play("x")
    shape, fs, kw = played[0]
    print(f"  h1.play('x'): file is {h1.sampling_rate} Hz, sd.play gets no samplerate, "
          f"device default = {fs} Hz -> speed x{fs / h1.sampling_rate:.4f}, "
          f"duration {shape[0] / fs:.4f} s instead of {shape[0] / h1.sampling_rate:.4f} s")


def nan():
    """NaN and inf samples against the clipping rule."""
    x = 0.1 * np.ones(1000); x[10] = np.nan
    n = wav("nan.wav", x)
    y = 0.1 * np.ones(1000); y[10] = np.nan; y[20] = 5.0
    m = wav("nan_clip.wav", y)
    for name in (n, m):
        cfg = {"SoundDevice": {"s": {"file": name}}}
        print(f"  {name}: check_stimuli ->", quiet_check(cfg))
        h = attempt(f"SoundDevice({name})", lambda: SoundDevice(dict(cfg), tmp))
        if h is not None:
            t = h.stimuli["s"]["signal"].time
            print(f"    loaded: {int(np.isnan(t).sum())} NaN samples, max finite abs = {np.nanmax(np.abs(t)):.2f}")


def empty():
    """A WAV with zero frames, and a truncated WAV."""
    e = wav("empty.wav", np.zeros(0))
    cfg = {"SoundDevice": {"s": {"file": e}}}
    print("  check_stimuli(empty.wav, strict=False) ->", quiet_check(cfg))
    attempt("SoundDevice(empty.wav)", lambda: SoundDevice(dict(cfg), tmp))
    full = wav("full.wav", 0.1 * np.ones(44100), subtype="PCM_16")
    raw = (tmp / full).read_bytes()
    for frac in (0.5, 0.01):
        (tmp / "trunc.wav").write_bytes(raw[:44 + int((len(raw) - 44) * frac)])
        cfg = {"SoundDevice": {"s": {"file": "trunc.wav"}}}
        r = quiet_check(cfg)
        h = attempt(f"SoundDevice(truncated to {frac:.0%} of data)", lambda: SoundDevice(dict(cfg), tmp))
        n = h.stimuli["s"]["signal"].n_samples if h else None
        print(f"    check_stimuli -> {r}; samples loaded {n} of 44100 the header promises")
    (tmp / "hdr.wav").write_bytes(raw[:30])
    print("  header cut at 30 bytes ->", quiet_check({"SoundDevice": {"s": {"file": "hdr.wav"}}}))


def osc():
    """Scalar and malformed OSC args, null blocks."""
    base = lambda **st: {"output": "osc", "OSCHandler": {"stimuli": {"s": st}}}
    for args in ("go", 1, 2.5, None, {"a": 1}):
        cfg = base(address="/play", args=args)
        ok = quiet_check(cfg)
        FakeClient.sent.clear()
        h = attempt(f"args={args!r}: build", lambda: build_stimuli_handler(cfg))
        if h:
            attempt(f"args={args!r}: play", lambda: h.play("s"))
        print(f"    check_stimuli -> {ok}; sent = {FakeClient.sent}")
    for sa in ("off", 0):
        cfg = {"output": "osc", "OSCHandler": {"stop_address": "/stop", "stop_args": sa,
                                              "stimuli": {"s": {"address": "/p"}}}}
        FakeClient.sent.clear()
        h = attempt(f"stop_args={sa!r}: build", lambda: build_stimuli_handler(cfg))
        if h:
            h.stop()
        print(f"    check_stimuli -> {quiet_check(cfg)}; sent = {FakeClient.sent}")
    for label, block in (("OSCHandler: null", None), ("stimuli: null", {"stimuli": None}),
                         ("stimuli: {}", {"stimuli": {}}), ("no stimuli key", {"ip": "127.0.0.1"}),
                         ("port: abc", {"port": "abc", "stimuli": {"s": {"address": "/p"}}}),
                         ("address: 5", {"stimuli": {"s": {"address": 5}}}),
                         ("address: null", {"stimuli": {"s": {"address": None}}}),
                         ("address: play (no slash)", {"stimuli": {"s": {"address": "play"}}})):
        cfg = {"output": "osc", "OSCHandler": block}
        ok = quiet_check(cfg)
        h = attempt(f"{label}: build", lambda: build_stimuli_handler(cfg))
        print(f"    check_stimuli -> {ok}")
        if h and h.stimuli:
            FakeClient.sent.clear(); attempt("    play", lambda: h.play("s")); print("    sent =", FakeClient.sent)


def osc_real():
    """What python-osc itself builds for the odd addresses (no socket)."""
    from pythonosc.osc_message_builder import OscMessageBuilder
    for address in (5, None, "play"):
        def build():
            b = OscMessageBuilder(address=address)
            return b.build().dgram
        attempt(f"OscMessageBuilder(address={address!r})", build)


def output_key():
    """Values of output: against the factory and the pre-flight check."""
    f = wav("ok.wav", 0.1 * np.ones(100))
    for value in (None, "", "SoundDevice", " OSC ", "sound_device", True, ["osc"]):
        cfg = {"output": value, "SoundDevice": {"s": {"file": f}},
               "OSCHandler": {"stimuli": {"s": {"address": "/p"}}}}
        ok = quiet_check(cfg)
        h = attempt(f"output={value!r}: build", lambda: build_stimuli_handler(cfg, tmp))
        print(f"    check_stimuli -> {ok}")


def mutate():
    """SoundDevice writes the signals into the caller's config dict."""
    f = wav("ok2.wav", 0.1 * np.ones(100))
    cfg = {"SoundDevice": {"s": {"file": f}}, "pairs": [{"a": "s", "b": "s"}]}
    import copy, yaml
    before = copy.deepcopy(cfg)
    SoundDevice(cfg, tmp)
    print("  config dict unchanged after SoundDevice(cfg):", cfg == before,
          "| keys of the entry:", list(cfg["SoundDevice"]["s"]))
    attempt("yaml.safe_dump(cfg) afterwards", lambda: len(yaml.safe_dump(cfg)))
    attempt("check_stimuli(cfg) afterwards", lambda: quiet_check(cfg))
    attempt("second SoundDevice(cfg)", lambda: type(SoundDevice(cfg, tmp)).__name__)


def ids():
    """Id forms: int/str/bool/float, the route check_stimuli takes against play()."""
    f = wav("ok3.wav", 0.1 * np.ones(100))
    import yaml
    text = "SoundDevice:\n  1: {file: ok3.wav}\n  yes: {file: ok3.wav}\n  1.0: {file: ok3.wav}\n  01: {file: ok3.wav}\n  null: {file: ok3.wav}\n"
    cfg = yaml.safe_load(text)
    print("  yaml keys:", [repr(k) for k in cfg["SoundDevice"]])
    h = attempt("build", lambda: SoundDevice(cfg, tmp))
    for used in (1, "1", True, "yes", "01", 1.0, None, "None"):
        r = quiet_check(yaml.safe_load(text), required_ids=[used])
        def play():
            try:
                h.play(used); return "played"
            except Exception:
                h.play(str(used)); return "played via str"
        attempt(f"used {used!r}: check -> {r}; play", play)


def shapes():
    """Mono, stereo, many channels, one sample; what play hands to sounddevice."""
    cfgs = {"mono": 0.1 * np.ones(100), "stereo": 0.1 * np.ones((100, 2)),
            "ch6": 0.1 * np.ones((100, 6)), "one": [0.1]}
    block = {k: {"file": wav(k + ".wav", v)} for k, v in cfgs.items()}
    h = attempt("build", lambda: SoundDevice({"SoundDevice": block}, tmp, loop=True))
    for k in cfgs:
        played.clear(); h.play(k); print("   ", k, played[0][0], played[0][2])
    for sub, peak in (("PCM_16", 1.0), ("PCM_16", -1.0), ("PCM_16", 0.99997), ("PCM_24", 0.9999999), ("FLOAT", 1.0), ("FLOAT", 0.99999999)):
        x = np.zeros(100); x[5] = peak
        name = wav("p.wav", x, subtype=sub)
        print(f"    {sub} peak {peak}: check ->", quiet_check({"SoundDevice": {"s": {"file": name}}}))
    for spec in (None, {}, {"file": ""}, {"file": "."}, {"file": "nö such.wav"}, {"file": 5}, "ok.wav", {"file": ["ok.wav"]}):
        cfg = {"SoundDevice": {"s": spec}}
        print(f"    spec {spec!r}: check -> {quiet_check(cfg)}")
        attempt("      build", lambda: SoundDevice(cfg, tmp))
    for whole in (None, [], {"SoundDevice": None}, {"SoundDevice": []}, {"SoundDevice": {}}, "nope.yml"):
        attempt(f"SoundDevice({whole!r})", lambda: SoundDevice(whole, tmp))
        attempt(f"build_stimuli_handler({whole!r})", lambda: build_stimuli_handler(whole, tmp))
        print("      check ->", quiet_check(whole) if whole is not None else "skipped")
    u = wav("ünï côde 1.wav", 0.1 * np.ones(10))
    attempt("unicode name with space", lambda: type(SoundDevice({"SoundDevice": {"ü": {"file": u}}}, str(tmp) + "/")).__name__)


SECTIONS = dict(rates=rates, nan=nan, empty=empty, osc=osc, osc_real=osc_real,
                output_key=output_key, mutate=mutate, ids=ids, shapes=shapes)
which = sys.argv[1] if len(sys.argv) > 1 else "all"
for name, fn in SECTIONS.items():
    if which in ("all", name):
        print(f"== {name}")
        try:
            fn()
        except Exception:
            traceback.print_exc()
