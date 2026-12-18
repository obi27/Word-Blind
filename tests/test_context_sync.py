# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""The suggestions follow the text that is really in the box, and the strip sits still beside a box of ours."""
import os
import re
import textwrap
import types
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = open(os.path.join(HERE, "dyslexia_assistant.py"), encoding="utf-8").read()


def method(name):
    start = SRC.index("    def %s(self" % name)
    end = SRC.index("\n    def ", start + 10)
    return textwrap.dedent(SRC[start:end])


class Fake:
    def __init__(self, typed="", prev="", prev2=""):
        self.typed_buffer, self.prev_word_buffer, self.prev2_word_buffer = typed, prev, prev2
        self._tail = "x"
        self.all_suggestions = []
        self._mini_words_stale = False
        self.predictor = types.SimpleNamespace(predict=lambda b, prev_word="", limit=30, prev2_word="": [b + "!"])


def run(fake, text, exact=False):
    ns = {"re": re, "_swallowed": lambda: None}
    exec(method("_apply_context_text"), ns)
    return ns["_apply_context_text"](fake, text, exact)


class ContextSync(unittest.TestCase):
    def test_other_box_empty_clears_letters_left_from_before(self):
        f = Fake("d")
        self.assertTrue(run(f, ""))
        self.assertEqual(f.typed_buffer, "")
        self.assertTrue(f._mini_words_stale)

    def test_returning_to_a_box_with_a_started_word(self):
        f = Fake()
        self.assertTrue(run(f, "f"))
        self.assertEqual((f.typed_buffer, f.all_suggestions), ("f", ["f!"]))

    def test_text_ending_in_space_gives_next_word_context(self):
        f = Fake()
        run(f, "I want a ")
        self.assertEqual((f.typed_buffer, f.prev_word_buffer, f.prev2_word_buffer), ("", "a", "want"))

    def test_same_word_or_completed_word_is_left_alone(self):
        self.assertFalse(run(Fake("d"), "dans erhverv"))
        self.assertFalse(run(Fake("hel"), "hel"))

    def test_long_text_is_not_trusted_unless_the_cursor_is_known(self):
        self.assertFalse(run(Fake("x"), "a" * 500))
        self.assertFalse(run(Fake("x"), "line one\nline two"))
        self.assertTrue(run(Fake("x"), "line one\nline two", exact=True))


class StaysStill(unittest.TestCase):
    def test_one_line_box_of_ours_docks_the_strip_outside_the_box(self):
        self.assertIn("px, py = dock_position(own_box, own_box[0] + 8, width, height, area, above=above)", SRC)
        self.assertIn("caret, field, at_tail = (own_box[0] + 8, own_box[1], own_box[3]), own_box, False", SRC)

    def test_context_is_checked_while_the_strip_follows(self):
        follow = SRC[SRC.index("    def _mini_follow_tick(self):"):SRC.index("    def _tell_mini_visibility(self, visible):")]
        self.assertIn("self._poll_context()", follow)


class OwnBoxStays(unittest.TestCase):
    def test_the_box_stays_while_the_strip_has_the_focus(self):
        body = method("_own_input_widget")
        self.assertIn("on_strip", body)
        self.assertIn("self._own_widget = None", body)

    def test_chosen_word_goes_straight_into_our_box(self):
        self.assertIn("if self._insert_into_own_box(word, chars_to_erase, add_space):", SRC)

    def test_insert_into_entry(self):
        try:
            import tkinter as tk
            root = tk.Tk()
        except Exception:
            self.skipTest("needs a screen")
        try:
            entry = tk.Entry(root)
            entry.pack()
            entry.insert(0, "hello ik")
            entry.icursor("end")
            fake = types.SimpleNamespace(_own_input_widget=lambda: entry)
            ns = {"tk": tk, "_swallowed": lambda: None}
            exec(method("_insert_into_own_box"), ns)
            self.assertTrue(ns["_insert_into_own_box"](fake, "ikea", 2, True))
            self.assertEqual(entry.get(), "hello ikea ")
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
