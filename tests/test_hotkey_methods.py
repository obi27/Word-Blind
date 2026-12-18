# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""The app's shortcut methods, run without a screen and without a real keyboard."""
import os
import sys
import threading
import time
import types
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from dyslexia_app.core import hotkeys  # noqa: E402


class FakeKeyboard:
    def __init__(self):
        self.added, self.removed, self.pressed = [], [], set()

    def add_hotkey(self, combo, fn, suppress=False):
        self.added.append((combo, fn))
        self.suppressed = getattr(self, "suppressed", []) + ([combo] if suppress else [])
        return len(self.added)

    def remove_hotkey(self, handle):
        self.removed.append(handle)

    def is_pressed(self, key):
        return key in self.pressed


def load(kb):
    with open(os.path.join(HERE, "dyslexia_assistant.py"), encoding="utf-8") as f:
        src = f.read().replace("\r\n", "\n")
    a = src.index("    def _unregister_global_hotkeys(self):")
    b = src.index("    def _hotkey_change(self, action, after=None):")
    ns = {"FloatingWordSuggestionsPopup": type("FloatingWordSuggestionsPopup", (), {}), "keyboard": kb, "_hotkeys": hotkeys, "_swallowed": lambda: None, "time": time, "threading": threading,
          "LOG": types.SimpleNamespace(exception=lambda *a, **k: None), "tk": types.SimpleNamespace(TclError=Exception)}
    body = "\n".join(line[4:] if line.startswith("    ") else line for line in src[a:b].split("\n"))
    exec("class M:\n" + "\n".join("    " + line if line else line for line in body.split("\n")), ns)
    return ns["M"]


class Methods(unittest.TestCase):
    def make(self):
        kb = FakeKeyboard()
        M = load(kb)
        m = M()
        m.hotkeys = dict(hotkeys.DEFAULTS)
        m._hotkey_handles = []
        m.push_to_talk_key = m.hotkeys["speak"]
        m.calls = []
        m.ui = types.SimpleNamespace(call=lambda fn, *a: fn(*a))
        m._save_state_now = lambda: m.calls.append("save")
        m._is_system_off_without_function = lambda: False
        m.on_speak_clicked = lambda: m.calls.append("speak")
        m.on_read_clicked = lambda: m.calls.append("read")
        m._set_read_button_state = lambda v: m.calls.append(("btn", v))
        m._close_reader_banner = lambda: m.calls.append("close")
        m.tts = types.SimpleNamespace(is_playing=True, stop=lambda: m.calls.append("stop"),
                                      toggle_pause=lambda: m.calls.append("pause"))
        m.setup_completed = True
        return kb, m

    def test_registers_every_shortcut_and_skips_off_ones(self):
        kb, m = self.make()
        m.hotkeys["pause"] = ""
        m._register_global_hotkeys()
        combos = [c for c, _f in kb.added]
        self.assertEqual(len(combos), 5)  # the pick keys are read from the key stream instead
        self.assertNotIn(hotkeys.DEFAULTS["pause"], combos)

    def test_change_replaces_old_registrations(self):
        kb, m = self.make()
        m._register_global_hotkeys()
        first = list(m._hotkey_handles)
        m._hotkey_set("read", "ctrl+alt+k", after=lambda: m.calls.append("after"))
        self.assertEqual(kb.removed, first)
        self.assertIn("ctrl+alt+k", [c for c, _f in kb.added])
        self.assertIn("after", m.calls)
        self.assertEqual(m.hotkeys["read"], "ctrl+alt+k")

    def test_speak_change_updates_push_to_talk_and_reset_restores(self):
        kb, m = self.make()
        m._hotkey_set("speak", "ctrl+alt+m")
        self.assertEqual(m.push_to_talk_key, "ctrl+alt+m")
        m._hotkey_reset()
        self.assertEqual(m.hotkeys, hotkeys.DEFAULTS)
        self.assertEqual(m.push_to_talk_key, hotkeys.DEFAULTS["speak"])

    def test_actions(self):
        kb, m = self.make()
        for action in ("speak", "stop", "pause"):
            m._on_hotkey(action)
        self.assertEqual(m.calls[0], "speak")
        self.assertIn("stop", m.calls)
        self.assertIn("pause", m.calls)

    def test_read_waits_until_the_keys_are_let_go(self):
        kb, m = self.make()
        kb.pressed = {"alt"}
        m._on_hotkey("read")
        time.sleep(0.15)
        self.assertNotIn("read", m.calls)
        kb.pressed = set()
        time.sleep(0.2)
        self.assertIn("read", m.calls)

    def test_system_off_blocks_speaking_but_not_stopping(self):
        kb, m = self.make()
        m._is_system_off_without_function = lambda: True
        m._do_hotkey("speak")
        m._do_hotkey("read")
        self.assertNotIn("speak", m.calls)
        self.assertNotIn("read", m.calls)
        m._do_hotkey("stop")
        self.assertIn("stop", m.calls)


if __name__ == "__main__":
    unittest.main()
