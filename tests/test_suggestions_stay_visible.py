# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Regression tests for transiently empty word suggestions."""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = open(os.path.join(ROOT, "dyslexia_assistant.py"), encoding="utf-8").read()


class SuggestionsStayVisible(unittest.TestCase):
    def test_prediction_is_retried_before_hiding_the_menu(self):
        start = SRC.index("    def _follow_update(self):")
        end = SRC.index("    def _place_at_caret(self):", start)
        body = SRC[start:end]
        self.assertIn("self.predictor.predict(", body)
        self.assertIn("if self._visible:", body)
        self.assertIn("self._watch_idle()", body)
        self.assertNotIn("if not (self.typed_buffer or self.prev_word_buffer) or not self.all_suggestions:", body)


if __name__ == "__main__":
    unittest.main()
