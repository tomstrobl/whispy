#!/bin/zsh
# Break SoundDevice/OSCHandler on purpose, one edit at a time, and run the whole
# test suite. Run from the repo root on a clean tree; every edit is reverted.
F=whispy/interfaces/stimuli_handlers.py
run() { git diff --quiet && echo "  (edit did not apply)"; conda run -n whispy python -m pytest -q 2>&1 | grep -E "passed|failed" | tail -1; git checkout -- whispy; }
echo "M1 SoundDevice.play ignores loop";            sed -i '' "s/\['signal'\].time.T, loop=self.loop)/['signal'].time.T)/" $F; run
echo "M2 SoundDevice.play and stop never call sd.stop"; sed -i '' "s/^        sd.stop()$/        pass/" $F; run
echo "M3 sd.default.samplerate is never set";       sed -i '' "s/sd.default.samplerate = self.sampling_rate/pass/" $F; run
echo "M4 play passes time, not time.T (channels and samples swapped)"; sed -i '' "s/\['signal'\].time.T/['signal'].time/" $F; run
echo "M5 clipping rule > 1 in place of >= 1";       sed -i '' "s/self.peak >= 1/self.peak > 1/" whispy/utils/stimuli_checks.py; run
echo "M6 OSCHandler.play drops the args";           sed -i '' 's/self._send(entry\["address"\], entry.get("args", \[\]))/self._send(entry["address"], [])/' $F; run
