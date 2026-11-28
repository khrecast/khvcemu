"""khvcemu/gamepad.py: which phone key each controller button and stick direction presses (no window, no device)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from khvcemu import gamepad  # noqa: E402
from khvcemu.keys import AVK  # noqa: E402


class GamePadTests(unittest.TestCase):
    def test_the_buttons_match_the_android_app(self):
        s = gamepad.PadState()
        expect = {"A": "SELECT", "B": "CLR", "X": "STAR", "Y": "0", "DPAD_UP": "UP", "DPAD_DOWN": "DOWN",
                  "DPAD_LEFT": "LEFT", "DPAD_RIGHT": "RIGHT", "LEFTSHOULDER": "SOFT1", "RIGHTSHOULDER": "SOFT2",
                  "START": "SOFT1", "BACK": gamepad.QUIT}
        for name, key in expect.items():
            self.assertEqual(s.button(1, name, True), [(key, True)], name)
            self.assertEqual(s.button(1, name, False), [(key, False)], name)
        for key in set(gamepad.BUTTONS.values()) | set(gamepad.TRIGGERS.values()):
            self.assertTrue(key == gamepad.QUIT or key in AVK, key)
        self.assertEqual(s.button(1, "GUIDE", True), [], "a button we do not use does nothing")

    def test_the_stick_has_a_dead_zone_and_diagonals(self):
        s = gamepad.PadState()
        self.assertEqual(s.axis(1, "LEFTX", 0.3), [])
        self.assertEqual(s.axis(1, "LEFTX", -0.9), [("LEFT", True)])
        self.assertEqual(s.axis(1, "LEFTY", -0.8), [("UP", True)], "up and left together")
        self.assertEqual(s.axis(1, "LEFTX", 0.9), [("LEFT", False), ("RIGHT", True)])
        self.assertEqual(sorted(s.axis(1, "LEFTX", 0.0) + s.axis(1, "LEFTY", 0.0)), [("RIGHT", False), ("UP", False)])
        self.assertEqual(s.axis(1, "RIGHTX", 1.0), [], "the right stick does nothing")

    def test_the_stick_and_the_dpad_share_a_key(self):
        s = gamepad.PadState()
        self.assertEqual(s.button(1, "DPAD_UP", True), [("UP", True)])
        self.assertEqual(s.axis(1, "LEFTY", -1.0), [], "already held")
        self.assertEqual(s.button(1, "DPAD_UP", False), [], "the stick still holds it")
        self.assertEqual(s.axis(1, "LEFTY", 0.0), [("UP", False)])

    def test_triggers_are_the_softkeys(self):
        s = gamepad.PadState()
        self.assertEqual(s.axis(1, "TRIGGERLEFT", 0.2), [])
        self.assertEqual(s.axis(1, "TRIGGERLEFT", 0.9), [("SOFT1", True)])
        self.assertEqual(s.axis(1, "TRIGGERLEFT", 1.0), [])
        self.assertEqual(s.axis(1, "TRIGGERLEFT", 0.0), [("SOFT1", False)])
        self.assertEqual(s.axis(1, "TRIGGERRIGHT", 1.0), [("SOFT2", True)])

    def test_two_controllers_and_unplugging_one(self):
        s = gamepad.PadState()
        s.button(1, "A", True)
        self.assertEqual(s.button(2, "A", True), [])
        s.axis(2, "LEFTX", 1.0)
        self.assertEqual(sorted(s.unplug(2)), [("RIGHT", False)], "A is still held by the first one")
        self.assertEqual(s.button(1, "A", False), [("SELECT", False)])
        self.assertEqual(s.unplug(7), [], "an unknown controller")

    def test_a_press_after_a_missed_release_still_counts(self):
        s = gamepad.PadState()
        s.button(1, "A", True)
        self.assertEqual(s.button(1, "A", True), [("SELECT", True)], "the release never came (the window was away)")
        self.assertEqual(s.button(1, "A", False), [("SELECT", False)])

    def test_forget_drops_everything_without_changes(self):
        s = gamepad.PadState()
        s.button(1, "B", True)
        s.axis(1, "LEFTX", -1.0)
        s.forget()
        self.assertEqual(s.button(1, "B", False), [], "already let go by the window")
        self.assertEqual(s.axis(1, "LEFTX", -1.0), [("LEFT", True)], "a stick still leaning presses again")

    def test_the_stick_lets_go_only_well_inside_the_zone(self):
        s = gamepad.PadState()
        self.assertEqual(s.axis(1, "LEFTX", 0.6), [("RIGHT", True)])
        self.assertEqual(s.axis(1, "LEFTX", 0.45), [], "resting near the edge does not flicker")
        self.assertEqual(s.axis(1, "LEFTX", 0.3), [("RIGHT", False)])
        self.assertEqual(s.axis(1, "LEFTX", 0.45), [], "and it needs the full lean to come back")

    def test_axis_values(self):
        self.assertEqual(gamepad.axis_value(32767), 1.0)
        self.assertEqual(gamepad.axis_value(-32768), -1.0)
        self.assertEqual(gamepad.axis_value(0), 0.0)


if __name__ == "__main__":
    unittest.main()
