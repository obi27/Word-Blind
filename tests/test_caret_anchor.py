# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""The mini words when the program does not tell where its text cursor is: the start comes from the last click,
the place follows the typing, moves back when text is erased and does not restart from a stale mouse position."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dyslexia_app.ui.geometry import follow_caret, typed_columns  # noqa: E402

SRC = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dyslexia_assistant.py"),
           encoding="utf-8").read()
BODY = SRC[SRC.index("    def _typing_caret(self):"):SRC.index("    def _poll_click(self):")]


FIELD = [None]


class Pointer:
    x, y = 900, 300  # the mouse has wandered off since the click

    def winfo_pointerx(self):
        return self.x

    def winfo_pointery(self):
        return self.y


def make():
    ns = {"follow_caret": follow_caret, "typed_columns": typed_columns, "active_window_id": lambda: 1,
          "_swallowed": lambda: None, "foreground_is_own_process": lambda: False, "_uia": __import__("types").SimpleNamespace(cached_field=lambda w: FIELD[0]), "time": __import__("time")}
    exec("class M:\n" + BODY, ns)
    m = ns["M"]()
    m.win = Pointer()
    m._track_window = None
    m._track_state = None
    m._track_key = None
    m._track_cols = 0
    m._track_len = 0
    m._pick_flag = False
    m._pick_floor = None
    m._last_caret = None
    m._anchor = None
    m._field_key = None
    m._tail = ""
    m._anchor_t = 0.0
    m.prev_word_buffer = m.prev2_word_buffer = m.typed_buffer = ""
    m._caret = lambda: None
    m._forget_caret_track = lambda: None
    return m


class CaretAnchor(unittest.TestCase):
    def test_start_is_the_click_not_the_mouse_now(self):
        m = make()
        m._typing_caret()  # the window is noted
        m._anchor = (200, 90, 114)  # the click
        m._anchor_t = __import__('time').monotonic()
        m._track_state = None
        m._track_key = None
        m.typed_buffer = "a"
        x, top, bottom = m._typing_caret()
        self.assertEqual((x, top, bottom), (200, 90, 114))
        m.typed_buffer = "abc"
        self.assertEqual(m._typing_caret()[0], 200 + 2 * 8)

    def test_erasing_moves_back_but_never_before_the_start(self):
        m = make()
        m._anchor = (200, 90, 114)
        m._anchor_t = __import__('time').monotonic()
        m.typed_buffer = "a"
        m._typing_caret()
        m.typed_buffer = "abcd"
        right = m._typing_caret()[0]
        m.typed_buffer = "ab"
        self.assertLess(m._typing_caret()[0], right)
        m.typed_buffer = ""
        m._track_cols = -5
        self.assertEqual(m._typing_caret()[0], 200)


if __name__ == "__main__":
    unittest.main()


class FieldChange(unittest.TestCase):
    def test_another_box_forgets_the_old_place(self):
        m = make()
        FIELD[0] = (100, 100, 700, 130)
        m._typing_caret()
        m.typed_buffer, m.prev_word_buffer = "he", "oh"
        m._tail = "oh he"
        FIELD[0] = (300, 600, 900, 630)
        m._typing_caret()
        FIELD[0] = None
        self.assertEqual((m.typed_buffer, m.prev_word_buffer, m._tail), ("", "", ""))
        self.assertEqual(m._anchor[0], 308)
