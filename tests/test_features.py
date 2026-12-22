# Checks the newer features WITHOUT touching a real PC: every Windows
# call is faked.   Run:  python tests/test_features.py
import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.dont_write_bytecode = True
for name in ("psutil", "requests"):
    try:
        __import__(name)
    except ImportError:
        sys.modules[name] = types.ModuleType(name)
        sys.modules[name].Process = sys.modules[name].sensors_battery = None

import commands
import power_watch
import winkeys


def say(text):
    commands.pending_action = None
    return commands.try_command(text)


def battery(percent, plugged):
    return types.SimpleNamespace(percent=percent, power_plugged=plugged)


class Easy(unittest.TestCase):
    def test_light(self):
        message, plugged, warned = power_watch.check(None, False, battery(80, True))
        self.assertIsNone(message)
        message, plugged, warned = power_watch.check(plugged, warned, battery(80, False))
        self.assertIn("Light has gone", message)
        message, plugged, warned = power_watch.check(plugged, warned, battery(19, False))
        self.assertIn("low", message)
        message, plugged, warned = power_watch.check(plugged, warned, battery(18, False))
        self.assertIsNone(message)            # warns only once
        self.assertIn("back", power_watch.check(plugged, warned, battery(18, True))[0])

    def test_commands(self):
        with mock.patch.object(winkeys, "take_screenshot", return_value="shot"), \
             mock.patch.object(winkeys, "minimise_all", return_value="min"), \
             mock.patch.object(winkeys, "close_app", side_effect=lambda n: n), \
             mock.patch.object(commands, "briefing", return_value="brief"):
            self.assertEqual(say("Take a screenshot."), (True, "shot"))
            self.assertEqual(say("minimize everything"), (True, "min"))
            self.assertEqual(say("can you close Chrome"), (True, "chrome"))
            self.assertEqual(say("close this window"), (True, "this window"))
            self.assertEqual(say("good morning"), (True, "brief"))
        self.assertFalse(say("how do I take a screenshot")[0])
        self.assertFalse(say("how do I close a bank account")[0])

    def test_window_matching(self):
        self.assertTrue(winkeys._matches("chrome", "News - Google Chrome", "chrome"))
        self.assertTrue(winkeys._matches("vs code", "a.py - Visual Studio Code", "code"))
        # A page that only mentions the word must not be closed.
        self.assertFalse(winkeys._matches("word", "the word of god - Google Chrome", "chrome"))
        self.assertFalse(winkeys._matches("chrome", "chrome tips.txt - Notepad", "notepad"))


if __name__ == "__main__":
    unittest.main()
