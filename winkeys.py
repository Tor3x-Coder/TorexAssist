# ============================================================
#  winkeys.py  -  WINDOWS: SHORTCUTS, SCREENSHOTS, CLOSING WINDOWS
# ============================================================

import time

import psutil

VK_LWIN = 0x5B
VK_SNAPSHOT = 0x2C
VK_M = 0x4D
_KEY_UP = 2
_WM_CLOSE = 0x0010

# What you say  ->  other names the window or program may go by.
_ALIASES = {
    "chrome": ["chrome"],
    "edge": ["msedge"],
    "vs code": ["code", "visual studio code"],
    "vscode": ["code", "visual studio code"],
    "file explorer": ["explorer"],
    "calculator": ["calculatorapp", "calculator"],
    "word": ["winword"],
}


def _shortcut(*keys):
    """Hold the keys down in order, then let go."""
    import win32api
    for key in keys:
        win32api.keybd_event(key, 0, 0, 0)
    for key in reversed(keys):
        win32api.keybd_event(key, 0, _KEY_UP, 0)


def take_screenshot():
    try:
        _shortcut(VK_LWIN, VK_SNAPSHOT)     # Windows saves the picture itself
    except Exception:
        return "I could not take a screenshot."
    return "Screenshot taken. Look in Pictures, then Screenshots."


def minimise_all():
    try:
        _shortcut(VK_LWIN, VK_M)
    except Exception:
        return "I could not minimise the windows."
    return "Minimised everything."


def own_window():
    """The assistant's own black window (0 if there is none)."""
    try:
        import win32console
        return win32console.GetConsoleWindow()
    except Exception:
        return 0


def front_window():
    import win32gui
    return win32gui.GetForegroundWindow()


def target_window(say):
    """
    The window you want us to act on. If our own window is in front
    (you typed the command), give you 4 seconds to click the right one.
    Returns None if there is still nothing suitable.
    """
    window = front_window()
    if window and window != own_window():
        return window
    say("Click the window you want. I will wait 4 seconds.")
    time.sleep(4)
    window = front_window()
    if window and window != own_window():
        return window
    return None


def _open_windows():
    """[(handle, title, program name)] for every window you can see."""
    import win32gui
    import win32process
    found = []

    def visit(handle, _):
        title = win32gui.GetWindowText(handle)
        if not title or not win32gui.IsWindowVisible(handle):
            return True
        if title == "Program Manager" or handle == own_window():
            return True
        try:
            pid = win32process.GetWindowThreadProcessId(handle)[1]
            program = psutil.Process(pid).name().lower()
        except Exception:
            program = ""
        if program.endswith(".exe"):
            program = program[:-4]
        found.append((handle, title, program))
        return True

    win32gui.EnumWindows(visit, None)
    return found


def _matches(name, title, program):
    wanted = [name] + _ALIASES.get(name, [])
    title = title.lower()
    for word in wanted:
        if program == word:
            return True
        # The app name is normally the LAST part: "Page - Google Chrome".
        last_part = title.split(" - ")[-1]
        if last_part == word or last_part.endswith(" " + word):
            return True
    return False


def close_app(name):
    """
    Ask the matching windows to close, like clicking the X. An app
    with unsaved work will still ask you before closing.
    """
    import win32gui
    try:
        if name in ("this", "this window", "that window"):
            handle = front_window()
            if not handle or handle == own_window():
                return "Click the window first, then ask me again."
            win32gui.PostMessage(handle, _WM_CLOSE, 0, 0)
            return "Closing it."
        handles = [h for h, title, program in _open_windows()
                   if _matches(name, title, program)]
        for handle in handles:
            win32gui.PostMessage(handle, _WM_CLOSE, 0, 0)
    except Exception:
        return "I could not close that."
    if not handles:
        return "I do not see an open window for " + name + "."
    return "Closing " + name + "."
