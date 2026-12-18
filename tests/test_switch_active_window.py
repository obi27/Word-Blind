# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""The floating suggestions must follow the application that receives each keystroke."""
import os
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = open(os.path.join(HERE, "dyslexia_assistant.py"), encoding="utf-8").read()


class SwitchActiveWindow(unittest.TestCase):
    def test_global_key_handler_remembers_receiving_window(self):
        start = SRC.index("    def _handle_typed_token(self, token, char=\"\"):")
        end = SRC.index("    def ", start + 8)
        body = SRC[start:end]
        self.assertIn("self._last_key_window = active_window_id()", body)
        self.assertIn("self._last_key_t = time.monotonic()", body)

    def test_watchdog_switches_to_new_window_after_a_real_keystroke(self):
        start = SRC.index("    def _mini_keep_alive(self):")
        end = SRC.index("    def _verify_click(self, x, y):", start)
        body = SRC[start:end]
        self.assertIn("active == self._last_key_window", body)
        self.assertIn("now - self._last_key_t < 1.5", body)
        self.assertIn("self._activate_typed_window(active)", body)

    def test_window_switch_resets_old_caret_and_restores_its_own_word_context(self):
        start = SRC.index("    def _activate_typed_window(self, window):")
        end = SRC.index("    def _mini_keep_alive(self):", start)
        body = SRC[start:end]
        self.assertIn("self._save_box_memory()", body)
        self.assertIn("self._forget_caret_track()", body)
        self.assertIn("self._load_box_memory(self._mini_box_id)", body)
        self.assertIn("self._mini_geom = None", body)
        self.assertIn("self._place_mini(fast_field=True)", body)


if __name__ == "__main__":
    unittest.main()
