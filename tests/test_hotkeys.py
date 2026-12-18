# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dyslexia_app.core import hotkeys as h  # noqa: E402


class Hotkeys(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(h.normalize("Control + Alt + R"), "ctrl+alt+r")
        self.assertEqual(h.normalize("shift+ctrl+Space"), "ctrl+shift+space")
        self.assertEqual(h.normalize("left windows+escape"), "windows+esc")
        self.assertEqual(h.normalize("ctrl+alt"), "")
        self.assertEqual(h.normalize("ctrl+a+b"), "")
        self.assertEqual(h.normalize(""), "")

    def test_validate(self):
        cur = dict(h.DEFAULTS)
        self.assertIsNone(h.validate("ctrl+alt+k", "read", cur))
        self.assertEqual(h.validate("k", "read", cur), "too_plain")
        self.assertEqual(h.validate("shift+k", "read", cur), "too_plain")
        self.assertIsNone(h.validate("f9", "read", cur))
        self.assertEqual(h.validate("ctrl+c", "read", cur), "reserved")
        self.assertEqual(h.validate("ctrl+alt+s", "read", cur), "taken")
        self.assertIsNone(h.validate("ctrl+alt+s", "stop", cur))  # its own current value is fine
        self.assertEqual(h.validate("ctrl+alt", "read", cur), "no_key")

    def test_merge(self):
        self.assertEqual(h.merge(None), h.DEFAULTS)
        self.assertEqual(h.merge({"read": "Ctrl+Alt+K"})["read"], "ctrl+alt+k")
        self.assertEqual(h.merge({"read": ""})["read"], "")
        self.assertEqual(h.merge({"read": "nonsense+++"})["read"], h.DEFAULTS["read"])
        self.assertEqual(h.merge({"read": "ctrl+c"})["read"], h.DEFAULTS["read"])
        clash = h.merge({"read": "ctrl+alt+s"})  # same as stop: the later action is switched off
        self.assertEqual(clash["read"], "ctrl+alt+s")
        self.assertEqual(clash["stop"], "")

    def test_display(self):
        self.assertEqual(h.display("ctrl+shift+space"), "Ctrl+Shift+Space")
        self.assertEqual(h.display("ctrl+alt+r"), "Ctrl+Alt+R")
        self.assertEqual(h.display(""), "—")


class PickShortcuts(unittest.TestCase):
    def test_pick_defaults_type_nothing(self):
        for action in ("pick1", "pick2", "pick3"):
            self.assertTrue(h.DEFAULTS[action].startswith("alt+"))
        self.assertEqual([h.DEFAULTS[a] for a in ("pick1", "pick2", "pick3")], ["alt+z", "alt+x", "alt+c"])

    def test_old_ctrl_shift_digit_defaults_are_replaced(self):
        merged = h.merge({"pick1": "ctrl+shift+1", "pick2": "ctrl+shift+2", "pick3": "ctrl+shift+3"})
        self.assertEqual([merged[a] for a in ("pick1", "pick2", "pick3")], ["alt+z", "alt+x", "alt+c"])

    def test_own_choice_is_kept(self):
        self.assertEqual(h.merge({"pick1": "ctrl+alt+1"})["pick1"], "ctrl+alt+1")

    def test_old_alt_digit_shortcuts_are_replaced(self):
        merged = h.merge({"pick1": "alt+1", "pick2": "alt+2", "pick3": "alt+3", "speak": "ctrl+alt+m"})
        self.assertEqual(merged["pick1"], h.DEFAULTS["pick1"])
        self.assertEqual(merged["speak"], "ctrl+alt+m")


if __name__ == "__main__":
    unittest.main()
