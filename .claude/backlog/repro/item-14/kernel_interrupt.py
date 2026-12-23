"""A1: does a kernel interrupt end a cell that waits for a whispy window?
Run from the repo root: conda run -n whispy python .claude/backlog/repro/item-14/kernel_interrupt.py
A real ipykernel with offscreen Qt; no window opens and no sound is played."""
import os
import queue
import time

from jupyter_client.manager import KernelManager

env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
km = KernelManager()
km.start_kernel(env=env, cwd=os.path.abspath("examples"))
kc = km.client()
kc.start_channels()
kc.wait_for_ready(timeout=60)


def execute(code, limit, interrupt_after=None):
    """Run a cell; return whether it ended within ``limit`` seconds, and its errors."""
    # ipykernel can miss a request that arrives while it returns to its Qt loop,
    # also without whispy (`%gui qt6`), and then waits for the next one
    time.sleep(0.5)
    message_id = kc.execute(code)
    start, sent, errors = time.time(), False, []
    while time.time() - start < limit:
        if interrupt_after and not sent and time.time() - start > interrupt_after:
            km.interrupt_kernel()
            sent = True
        try:
            message = kc.get_iopub_msg(timeout=0.3)
        except queue.Empty:
            continue
        if message["parent_header"].get("msg_id") != message_id:
            continue
        if message["msg_type"] == "error":
            errors.append(message["content"]["ename"])
        if (message["msg_type"] == "status"
                and message["content"]["execution_state"] == "idle"):
            return f"ended after {time.time() - start:.1f} s", errors
    return f"STILL BUSY after {limit} s", errors


try:
    print("setup:", *execute(
        "import sys; sys.path.insert(0, '..')\n"
        "from whispy.ui import ExperimentHost, InfoWindow", 60))
    print("control, time.sleep + interrupt:", *execute(
        "import time; time.sleep(20)", 8, interrupt_after=2))
    print("waiting window + interrupt:", *execute(
        "host = ExperimentHost()\nInfoWindow('hi', parent=host, blocking=True)",
        10, interrupt_after=2))
    print("host.close() in the next cell:", *execute("host.close()", 5))
finally:
    kc.stop_channels()
    km.shutdown_kernel(now=True)
