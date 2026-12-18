# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Backspace keeps the suggestions alive: the words before the cursor come back from the text just typed."""
import os
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = open(os.path.join(HERE, "dyslexia_assistant.py"), encoding="utf-8").read().replace("\r\n", "\n")
a = SRC.index("    @staticmethod\n    def _context_from_tail(tail):")
b = SRC.index("    def _pick_held(self, mods):")
ns = {}
exec("class M:\n" + SRC[a:b], ns)
ctx = ns["M"]._context_from_tail


class Context(unittest.TestCase):
    def test_partial_word_and_two_before(self):
        self.assertEqual(ctx("i went to the sho"), ("sho", "the", "to"))

    def test_after_a_space_the_last_word_is_previous(self):
        self.assertEqual(ctx("i went to "), ("", "to", "went"))

    def test_backspace_over_the_space_brings_the_word_back(self):
        self.assertEqual(ctx("i went to"), ("to", "went", "i"))

    def test_punctuation_ends_the_chain(self):
        self.assertEqual(ctx("hello, wor"), ("wor", "", ""))
        self.assertEqual(ctx("hello, "), ("", "", ""))

    def test_empty(self):
        self.assertEqual(ctx(""), ("", "", ""))


class SourceChecks(unittest.TestCase):
    def test_enter_moves_the_estimate_down(self):
        self.assertIn('if low_name == "enter":\n                        self._new_line()', SRC)


if __name__ == "__main__":
    unittest.main()
