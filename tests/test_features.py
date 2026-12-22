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

import tempfile

import clicker
import commands
import dictation
import main
import speaker
import ctypes
import file_finder
import typer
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


class Files(unittest.TestCase):
    def test_find(self):
        with tempfile.TemporaryDirectory() as top:
            os.makedirs(os.path.join(top, "Games", "Blood Strike"))
            os.makedirs(os.path.join(top, "AppData"))
            open(os.path.join(top, "Games", "bloodstrike_setup.exe"), "w").close()
            open(os.path.join(top, "AppData", "bloodstrike.log"), "w").close()
            found, complete = file_finder.find("blood strike", [top])
            self.assertTrue(complete)
            self.assertEqual(sorted(os.path.basename(p) for p in found),
                             ["Blood Strike", "bloodstrike_setup.exe"])

    def test_commands(self):
        with mock.patch.object(commands, "find_files", side_effect=lambda q: q):
            self.assertEqual(say("Can you find a bloodstrike file for me?"), (True, "bloodstrike"))
            self.assertEqual(say("find a file called budget"), (True, "budget"))
        self.assertFalse(say("find me a good recipe")[0])
        self.assertFalse(say("find my files")[0])

    def test_nothing_opens_without_yes(self):
        with mock.patch.object(file_finder, "find", return_value=(["/a/x.txt"], True)), \
             mock.patch.object(file_finder, "show_in_explorer", return_value="opened") as show:
            self.assertIn("Say yes or no", say("find x file")[1])
            show.assert_not_called()
            self.assertEqual(commands.try_command("yes"), (True, "opened"))

class Typing(unittest.TestCase):
    def test_type_command(self):
        with mock.patch.object(typer, "type_for_user", side_effect=lambda t, s: t):
            self.assertEqual(say("Type See you at 5, Ada."), (True, "See you at 5, Ada."))
            self.assertEqual(say("can you type shut down"), (True, "shut down"))
        self.assertFalse(say("what type of dog is that")[0])

    def test_windows_shapes(self):
        if ctypes.sizeof(ctypes.c_void_p) == 8:
            self.assertEqual(ctypes.sizeof(typer._Input), 40)
        self.assertEqual(typer.key_codes("a\nb"), [97, 32, 98])
        self.assertEqual(len(typer.key_codes("\U0001F600")), 2)

class Dictation(unittest.TestCase):
    def run_it(self, heard, windows=None):
        sent = []
        replies = iter(heard)
        front = iter(windows or [1] * 20)
        with mock.patch.object(winkeys, "target_window", return_value=1), \
             mock.patch.object(winkeys, "front_window", side_effect=lambda: next(front)), \
             mock.patch.object(typer, "send", side_effect=lambda t: sent.append(t) or True), \
             mock.patch.object(speaker, "say"):
            dictation.run(lambda timeout: next(replies), lambda: None)
        return sent

    def test_stop_words(self):
        self.assertEqual(self.run_it(["shut down", "see you stop typing"]),
                         ["shut down ", "see you "])
        self.assertEqual(self.run_it(["Stop typing."]), [])

    def test_stops_when_quiet_or_window_changes(self):
        self.assertEqual(self.run_it(["hi", "", ""]), ["hi "])
        self.assertEqual(self.run_it(["one", "two"], windows=[1, 2]), ["one "])

    def test_started_from_main(self):
        with mock.patch.object(dictation, "run") as run, \
             mock.patch.object(main.brain, "ask") as ask:
            self.assertTrue(main.handle("Type what I say."))
            run.assert_called_once()
            ask.assert_not_called()

class Clicking(unittest.TestCase):
    def controls(self, *names):
        return [(n, mock.Mock()) for n in names]

    def click(self, said, controls, windows=(1, 1)):
        fronts = iter(windows)
        with mock.patch.object(clicker, "_controls", return_value=controls), \
             mock.patch.object(winkeys, "target_window", side_effect=lambda s: next(fronts)):
            first = say(said)[1]
            second = commands.try_command("yes")[1] if commands.pending_action else None
        return first, second

    def test_safe_click(self):
        items = self.controls("&Save (Ctrl+S)", "Unsaved files")
        self.assertIn("Clicked", self.click("click the save button", items)[0])
        items[0][1].click_input.assert_called_once()
        items[1][1].click_input.assert_not_called()

    def test_two_matches_means_no_click(self):
        items = self.controls("Play", "Play")
        self.assertIn("did not click", self.click("click play", items)[0])
        items[0][1].click_input.assert_not_called()

    def test_risky_asks_first(self):
        items = self.controls("Send")
        with mock.patch.object(clicker, "_controls", return_value=items), \
             mock.patch.object(winkeys, "target_window", return_value=1):
            self.assertIn("yes or no", say("click send")[1])
            commands.try_command("no")
        items[0][1].click_input.assert_not_called()
        self.assertEqual(self.click("click send", items)[1], "Clicked Send.")
        items[0][1].click_input.assert_called_once()

    def test_window_changed_before_yes(self):
        items = self.controls("Delete")
        self.assertIn("did not click", self.click("click delete", items, (1, 2))[1])
        items[0][1].click_input.assert_not_called()


if __name__ == "__main__":
    unittest.main()
