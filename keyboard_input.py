# ============================================================
#  keyboard_input.py  -  TYPE TO IT WHEN THE MIC STRUGGLES
# ============================================================
#  Type in the assistant's black window and press Enter.
# ============================================================

import queue
import sys
import threading

typed = queue.Queue()


def _read():
    while True:
        try:
            line = sys.stdin.readline()
        except Exception:
            return
        if not line:                  # no keyboard (hidden window)
            return
        if line.strip():
            typed.put(line.strip())


def start():
    if sys.stdin is None:             # running hidden with pythonw
        return
    threading.Thread(target=_read, daemon=True).start()


def waiting():
    return not typed.empty()
