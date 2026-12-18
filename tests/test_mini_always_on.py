# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Regression checks for the always-enabled mini suggestion strip."""
import os
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = open(os.path.join(HERE, "dyslexia_assistant.py"), encoding="utf-8").read()


class MiniAlwaysOn(unittest.TestCase):
    def test_enabled_strip_is_only_hidden_when_setting_is_off(self):
        start = SRC.index("    def _update_mini(self):")
        end = SRC.index("    def _tell_mini_visibility", start)
        method = SRC[start:end]
        self.assertIn("if not self._mini_on():", method)
        self.assertIn("self._hide_mini()", method)
        self.assertIn('words = ["…"]', method)
        self.assertNotIn("if not words:\n            if self._mini_on():", method)

    def test_empty_prefix_requests_next_word_suggestions(self):
        start = SRC.index("    def _update_mini(self):")
        end = SRC.index("    def _tell_mini_visibility", start)
        method = SRC[start:end]
        self.assertIn('self.predictor.predict(\n                    "", prev_word=self.prev_word_buffer', method)

    def test_backspace_rebuilds_context_from_remaining_text(self):
        self.assertIn('buf, prev, prev2 = self._context_from_tail(self._tail)', SRC)
        self.assertIn('self.typed_buffer, self.prev_word_buffer, self.prev2_word_buffer = buf, prev, prev2', SRC)


if __name__ == "__main__":
    unittest.main()
