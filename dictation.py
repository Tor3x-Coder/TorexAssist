# ============================================================
#  dictation.py  -  "TYPE WHAT I SAY"
# ============================================================
#  Everything you say is typed into one window until you say
#  "stop typing". Nothing you say here runs as a command.
#
#  It also stops by itself if you go quiet twice, or if a different
#  window comes to the front, so words never land in the wrong place.
# ============================================================

import re

import speaker
import typer
import winkeys

QUIET_SECONDS = 10

_STOP = re.compile(r"[\s,.!?]*\b(?:stop|end) (?:typing|dictation|dictating)\b[\s.!?]*$",
                   re.IGNORECASE)


def run(listen, beep):
    """listen(timeout=...) returns what was said, beep() means 'go on'."""
    window = winkeys.target_window(speaker.say)
    if window is None:
        speaker.say("I did not find a window to type in.")
        return
    speaker.say("Go ahead. Say stop typing when you are done.")

    quiet = 0
    while True:
        beep()
        spoken_before = speaker.times_spoken
        heard = listen(timeout=QUIET_SECONDS)

        # If I spoke meanwhile (a timer, "light has gone"), the mic
        # heard ME. Throw that away.
        if speaker.times_spoken != spoken_before:
            continue

        if not heard:
            quiet += 1
            if quiet >= 2:
                break
            continue
        quiet = 0

        finished = _STOP.search(heard)
        if finished:
            heard = heard[:finished.start()]

        if heard.strip():
            if winkeys.front_window() != window:
                speaker.say("You changed windows, so I stopped typing.")
                return
            if not typer.send(heard.strip() + " "):
                speaker.say("Windows would not let me type there.")
                return
        if finished:
            break
    speaker.say("I have stopped typing.")
