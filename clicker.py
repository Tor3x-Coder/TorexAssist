# ============================================================
#  clicker.py  -  "CLICK SAVE"
# ============================================================
#  Clicks a button or link BY ITS NAME, in the front window.
#  It never guesses a position on the screen.
#
#  Safety rules:
#    * the name must match; if two things match, it does not click
#    * send / delete / buy and the like are asked about first
#
#  Games draw their own buttons, so this cannot see them.
#  Needs:  pip install pywinauto
# ============================================================

import re

_KINDS = {"Button", "SplitButton", "Hyperlink", "MenuItem", "TabItem",
          "ListItem", "TreeItem", "CheckBox", "RadioButton"}

_RISKY = re.compile(
    r"\b(send|delete|remove|erase|discard|don'?t save|format|reset|buy|pay|"
    r"purchase|order|checkout|transfer|submit|post|publish|share|install|"
    r"uninstall|sign out|log ?out|yes|ok|okay|confirm|accept|allow|agree|"
    r"continue|replace|overwrite|empty)\b", re.IGNORECASE)


def _clean(name):
    """'&Save  (Ctrl+S)' -> 'save'."""
    name = re.sub(r"\(.*?\)", "", name.lower().replace("&", ""))
    return " ".join(name.strip(" .…>").split())


def _controls(window):
    """[(name, control)] for everything clickable in the window."""
    from pywinauto import Desktop
    top = Desktop(backend="uia").window(handle=window).wrapper_object()
    found = []
    for control in top.descendants():
        try:
            info = control.element_info
            if (info.control_type in _KINDS and info.name
                    and control.is_visible() and control.is_enabled()):
                found.append((info.name, control))
        except Exception:
            continue          # it vanished while we were looking
    return found


def pick(target, controls):
    """All the controls that match what you said."""
    target = _clean(target)
    exact = [c for c in controls if _clean(c[0]) == target]
    if exact:
        return exact
    # "click save" may also mean "Save changes", but not "Unsaved".
    return [c for c in controls if _clean(c[0]).startswith(target + " ")]


def click(target, window, confirmed_name=None):
    """
    Returns (reply, name_needing_confirmation or None).
    confirmed_name is what you already said yes to.
    """
    try:
        matches = pick(target, _controls(window))
    except ImportError:
        return "I need pywinauto for clicking. Run pip install pywinauto.", None
    except Exception:
        return "I could not look inside that window.", None

    if not matches:
        return "I cannot see anything called " + target + " to click.", None
    if len(matches) > 1:
        return ("I see " + str(len(matches)) + " things called " + target +
                ", so I did not click."), None

    name, control = matches[0]
    if confirmed_name is None and (_RISKY.search(name) or _RISKY.search(target)):
        return "Should I click " + name + "? Say yes or no.", name
    if confirmed_name is not None and name != confirmed_name:
        return "The window changed, so I did not click.", None
    try:
        control.click_input()
    except Exception:
        return "I could not click " + name + ".", None
    return "Clicked " + name + ".", None
