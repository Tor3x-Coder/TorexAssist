# ============================================================
#  file_finder.py  -  "FIND A BLOOD STRIKE FILE"
# ============================================================
#  Looks through NAMES of files and folders only. It never reads
#  what is inside them and never runs them.
# ============================================================

import os
import re
import string
import subprocess
import time

SEARCH_SECONDS = 20
MAX_RESULTS = 50

# Huge system folders where your own things never are.
_SKIP = {"windows", "appdata", "programdata", "$recycle.bin",
         "system volume information", "node_modules", "__pycache__"}


def _squash(text):
    """'Blood_Strike' and 'bloodstrike' both become 'bloodstrike'."""
    return re.sub(r"[\W_]+", "", text.lower())


def search_places():
    """Your own folders first, then installed programs and other drives."""
    places = [os.path.expanduser("~")]
    for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)"):
        if os.environ.get(variable):
            places.append(os.environ[variable])
    if os.name == "nt":
        system = os.environ.get("SYSTEMDRIVE", "C:").upper()
        for letter in string.ascii_uppercase:
            drive = letter + ":\\"
            if letter + ":" != system and os.path.isdir(drive):
                places.append(drive)
    return places


def find(query, places=None, seconds=SEARCH_SECONDS):
    """
    Returns (list of full paths, searched_everything).
    A name matches when it contains every word you said.
    """
    words = [_squash(word) for word in query.split()]
    words = [word for word in words if word]
    if not words:
        return [], True
    results = []
    deadline = time.time() + seconds
    for place in places or search_places():
        for root, folders, files in os.walk(place):
            if time.time() > deadline:
                return results, False
            folders[:] = [f for f in folders
                          if f.lower() not in _SKIP and not f.startswith(".")]
            for name in folders + files:
                squashed = _squash(name)
                if all(word in squashed for word in words):
                    path = os.path.join(root, name)
                    if path not in results:
                        results.append(path)
                    if len(results) >= MAX_RESULTS:
                        return results, False
    return results, True


def show_in_explorer(path):
    """Open the folder with the file highlighted. Does NOT run the file."""
    subprocess.Popen('explorer /select,"' + path + '"')
    return "Opening the folder."
