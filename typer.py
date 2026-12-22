# ============================================================
#  typer.py  -  TYPES FOR YOU
# ============================================================
#  Sends letters to whatever window is in front, exactly as if you
#  typed them. It NEVER presses Enter, so nothing gets sent without
#  you.
# ============================================================

import ctypes

import winkeys

_UNICODE = 0x0004
_KEY_UP = 0x0002
_KEYBOARD = 1


# These shapes must match what Windows expects, byte for byte.
class _KeyInput(ctypes.Structure):
    _fields_ = [("wVk", ctypes.c_uint16), ("wScan", ctypes.c_uint16),
                ("dwFlags", ctypes.c_uint32), ("time", ctypes.c_uint32),
                ("dwExtraInfo", ctypes.c_size_t)]


class _MouseInput(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_int32), ("dy", ctypes.c_int32),
                ("mouseData", ctypes.c_uint32), ("dwFlags", ctypes.c_uint32),
                ("time", ctypes.c_uint32), ("dwExtraInfo", ctypes.c_size_t)]


class _Union(ctypes.Union):
    _fields_ = [("ki", _KeyInput), ("mi", _MouseInput)]


class _Input(ctypes.Structure):
    _fields_ = [("type", ctypes.c_uint32), ("data", _Union)]


def key_codes(text):
    """The numbers Windows needs. Line breaks become spaces."""
    text = " ".join(text.splitlines()).replace("\t", " ")
    raw = text.encode("utf-16-le")
    return [int.from_bytes(raw[i:i + 2], "little") for i in range(0, len(raw), 2)]


def send(text):
    """Type the text into the front window. True if Windows accepted it."""
    try:
        send_input = ctypes.windll.user32.SendInput
        for code in key_codes(text):
            events = (_Input * 2)()
            for event, flags in zip(events, (_UNICODE, _UNICODE | _KEY_UP)):
                event.type = _KEYBOARD
                event.data.ki = _KeyInput(0, code, flags, 0, 0)
            if send_input(2, events, ctypes.sizeof(_Input)) != 2:
                return False
        return True
    except Exception:
        return False


def type_for_user(text, say):
    if winkeys.target_window(say) is None:
        return "I did not find a window to type in."
    if send(text):
        return "Typed it."
    return "Windows would not let me type there."
