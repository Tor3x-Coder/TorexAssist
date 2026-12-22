# ============================================================
#  power_watch.py  -  "LIGHT HAS GONE"
# ============================================================
#  Looks at the charger every few seconds and speaks up when it
#  stops or starts getting power, or when the battery is low.
# ============================================================

import threading
import time

import psutil

LOW_PERCENT = 20
CHECK_EVERY_SECONDS = 5


def check(was_plugged, warned_low, battery):
    """
    Compare with last time. Returns (message or None, plugged, warned_low).
    """
    plugged = battery.power_plugged
    if plugged is None:                      # Windows does not know
        return None, was_plugged, warned_low
    percent = round(battery.percent)
    message = None
    if was_plugged is True and not plugged:
        message = ("Light has gone, or your charger came out. Battery is at "
                   + str(percent) + " percent.")
    elif was_plugged is False and plugged:
        message = "Power is back. Charging now."
    if plugged:
        warned_low = False
    elif percent <= LOW_PERCENT and not warned_low:
        warned_low = True
        message = ((message + " " if message else "") +
                   "Your battery is low. Please charge soon.")
    return message, plugged, warned_low


def _watch(say):
    plugged, warned = None, False
    while True:
        try:
            battery = psutil.sensors_battery()
            if battery is None:              # desktop computer
                return
            message, plugged, warned = check(plugged, warned, battery)
            if message:
                say(message)
        except Exception as error:
            print("[power] " + str(error))
        time.sleep(CHECK_EVERY_SECONDS)


def start(say):
    threading.Thread(target=_watch, args=(say,), daemon=True).start()
