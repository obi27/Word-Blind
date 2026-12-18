# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""The mini strip must never stay on top of text that wraps onto a new line: it follows the bottom of the box."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dyslexia_app.ui.geometry import clip_field, dock_position  # noqa: E402

SRC = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dyslexia_assistant.py"),
           encoding="utf-8").read()
AREA = (0, 0, 1920, 1080)


class GrowingBox(unittest.TestCase):
    def test_strip_moves_down_with_every_new_line(self):
        ys = []
        for lines in range(1, 8):
            box = (500, 300, 900, 300 + 24 * lines + 16)  # each wrapped line makes the box 24 px taller
            ys.append(dock_position(box, 520, 150, 30, AREA)[1])
            self.assertGreaterEqual(ys[-1], box[3])  # always below the last line of text
        self.assertEqual(ys, sorted(set(ys)))  # and strictly further down each time

    def test_beside_the_box_when_there_is_no_room_above_or_below(self):
        x, y = dock_position((100, 10, 800, 1075), 300, 150, 26, AREA)
        self.assertEqual(x, 804)
        self.assertEqual(y, 1075 - 26 - 8)

    def test_box_taller_than_the_window_is_cut_at_the_window(self):
        self.assertEqual(clip_field((500, 300, 900, 2000), (0, 0, 1920, 1040)), (500, 300, 900, 1040))
        self.assertEqual(clip_field((500, 300, 900, 400), None), (500, 300, 900, 400))
        self.assertEqual(clip_field((500, 300, 900, 400), (0, 0, 100, 100)), (500, 300, 900, 400))


class Wiring(unittest.TestCase):
    def test_strip_is_replaced_while_it_waits_and_after_each_keystroke(self):
        self.assertIn("def _mini_follow_tick(self):", SRC)
        self.assertIn("self._place_mini(fast_field=True)", SRC)
        self.assertIn("refresh = 0.0 if fast_field else 0.1", SRC)

    def test_growing_box_is_not_a_new_box(self):
        self.assertIn("(field[0], field[1], field[2])", SRC)


if __name__ == "__main__":
    unittest.main()


class TailAndSlots(unittest.TestCase):
    def test_strip_goes_under_the_end_of_the_typed_text(self):
        self.assertIn("_uia.cached_tail(", SRC)
        self.assertIn("caret = pick_line(est, tail, recent)", SRC)
        uia = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "dyslexia_app", "integrations", "uia.py"), encoding="utf-8").read()
        self.assertIn("def cached_tail(", uia)

    def test_words_sit_in_equal_slots(self):
        self.assertIn('uniform="mini_slot"', SRC)
        self.assertIn("lbl.grid(row=0, column=2 * i, sticky=\"nsew\")", SRC)


class PredictedWrap(unittest.TestCase):
    BOX = (500, 300, 900, 340)  # one line of text so far, 400 px wide

    def test_a_guess_past_the_right_edge_folds_onto_the_next_line(self):
        from dyslexia_app.ui.geometry import wrap_caret
        x, top, bottom = wrap_caret((1000, 310, 334), (500, 300, 900, 380))
        self.assertEqual((top, bottom), (334, 358))  # one line further down
        self.assertTrue(508 <= x < 892)
        self.assertEqual(wrap_caret((600, 310, 334), (500, 300, 900, 380)), (600, 310, 334))  # inside: unchanged
        self.assertEqual(wrap_caret((1000, 310, 334), (500, 300, 900, 330)), (1000, 310, 334))  # one-line box

    def test_the_box_is_made_taller_before_the_program_says_so(self):
        from dyslexia_app.ui.geometry import grow_box
        box = (500, 300, 900, 380)
        grown = grow_box(box, (1300, 310, 334))  # wrapped twice by the letter count
        self.assertGreater(grown[3], box[3] - 1)
        self.assertEqual(grow_box(box, (600, 310, 334)), box)
        y_old = dock_position(box, 520, 150, 30, AREA)[1]
        y_new = dock_position(grow_box((500, 300, 900, 380), (1300, 340, 364)), 520, 150, 30, AREA)[1]
        self.assertGreaterEqual(y_new, y_old)


class AboveAndAlwaysOn(unittest.TestCase):
    def test_above_the_line_or_below_it(self):
        from dyslexia_app.ui.geometry import place_inline
        self.assertEqual(place_inline(300, 400, 424, 150, 30, AREA, above=True), (296, 366))
        self.assertEqual(place_inline(300, 400, 424, 150, 30, AREA), (296, 430))
        self.assertEqual(place_inline(300, 10, 34, 150, 30, AREA, above=True)[1], 40)  # no room above: below

    def test_box_docking_can_go_above_the_box(self):
        self.assertEqual(dock_position((500, 300, 900, 400), 520, 150, 30, AREA, above=True)[1], 266)

    def test_cursor_wins_unless_it_is_behind_the_end_of_the_text(self):
        from dyslexia_app.ui.geometry import pick_line
        tail = (700, 400, 424)
        self.assertEqual(pick_line((100, 400, 424), tail), (100, 400, 424))   # same line
        self.assertEqual(pick_line((100, 376, 400), tail), tail)              # one line behind: the text wrapped
        self.assertEqual(pick_line((100, 300, 324), tail), (100, 300, 324))   # clicked higher up: stays there
        self.assertEqual(pick_line((100, 330, 354), tail), (100, 330, 354))
        self.assertEqual(pick_line((100, 330, 354), tail, recent=True), tail)  # just picked a word: catches up
        self.assertEqual(pick_line((100, 700, 724), tail), tail)              # below the end of text: impossible
        self.assertEqual(pick_line(None, tail), tail)
        self.assertEqual(pick_line((5, 5, 9), None), (5, 5, 9))

    def test_the_watchdog_and_the_x_button(self):
        self.assertIn("def _mini_keep_alive(self):", SRC)
        self.assertIn("self.win.after(600, self._mini_heartbeat)", SRC)
        self.assertIn("def _close_clicked(self):", SRC)
        self.assertIn("for step in (self._refresh_list, self._follow_update, self._update_mini):", SRC)

    def test_setting_is_saved_and_shown(self):
        self.assertIn('"mini_pos": self.mini_pos_var.get()', SRC)
        self.assertIn('variable=self.mini_pos_var', SRC)
        self.assertIn('"mini_pos_side"', SRC)


class Side(unittest.TestCase):
    def test_beside_the_cursor_on_its_line(self):
        from dyslexia_app.ui.geometry import place_side
        x, y = place_side(300, 400, 424, 222, 30, AREA)
        self.assertEqual(x, 310)
        self.assertTrue(400 <= y + 15 <= 424 + 6)  # centred on the line
        x2, _ = place_side(330, 400, 424, 222, 30, AREA)
        self.assertEqual(x2 - x, 30)  # follows the cursor along

    def test_cursor_at_the_right_edge_goes_above_the_line(self):
        from dyslexia_app.ui.geometry import place_side
        x, y = place_side(1850, 400, 424, 222, 30, AREA)
        self.assertEqual(y, 400 - 30 - 4)
        self.assertLessEqual(x + 222, 1920)

    def test_guessed_cursor_in_a_tall_box_goes_outside_the_box(self):
        from dyslexia_app.ui.geometry import dock_side
        x, y = dock_side((500, 300, 900, 500), (700, 440, 464), 222, 30, AREA)
        self.assertEqual(x, 906)
        self.assertGreaterEqual(y, 300)
        x, y = dock_side((1500, 300, 1900, 500), (1700, 440, 464), 222, 30, AREA)
        self.assertEqual(x, 1500 - 6 - 222)  # no room on the right: outside the left edge

    def test_one_line_search_bar_follows_the_letters(self):
        from dyslexia_app.ui.geometry import dock_side
        a = dock_side((100, 40, 900, 70), (300, 45, 65), 222, 30, AREA)
        b = dock_side((100, 40, 900, 70), (340, 45, 65), 222, 30, AREA)
        self.assertEqual(b[0] - a[0], 40)

    def test_a_new_box_starts_the_place_again(self):
        self.assertIn("def _check_focus_change(self):", SRC)
        self.assertIn("self._check_focus_change()", SRC)


class MovesOnAfterAPick(unittest.TestCase):
    def test_strip_moves_on_at_once_then_hands_over_to_the_real_cursor(self):
        from dyslexia_app.ui.geometry import nudge_caret
        nudge = (300, 400, 56.0, 10.0)  # a seven letter word with its space
        caret, nudge = nudge_caret((300, 400, 424), nudge, 5.0)  # the program has not typed it yet
        self.assertEqual(caret, (356, 400, 424))
        caret, nudge = nudge_caret((358, 400, 424), nudge, 5.5)  # the cursor has arrived: done
        self.assertEqual((caret, nudge), ((358, 400, 424), None))

    def test_nudge_is_dropped_on_another_line_or_when_old(self):
        from dyslexia_app.ui.geometry import nudge_caret
        nudge = (300, 400, 56.0, 10.0)
        self.assertEqual(nudge_caret((50, 424, 448), nudge, 5.0), ((50, 424, 448), None))  # the text wrapped
        self.assertEqual(nudge_caret((300, 400, 424), nudge, 11.0), ((300, 400, 424), None))  # too old
        self.assertEqual(nudge_caret(None, nudge, 5.0), (None, nudge))

    def test_wiring(self):
        self.assertIn("self._mini_nudge = (base[0], base[1], moves * char_w", SRC)
        self.assertIn("caret, self._mini_nudge = nudge_caret(caret, self._mini_nudge, time.monotonic())", SRC)
        self.assertIn("def _move_mini(self, width, height, px, py):", SRC)


class NoHangOnSlowPrograms(unittest.TestCase):
    def test_password_check_gives_up_on_a_program_that_does_not_answer(self):
        from dyslexia_app.integrations import uia
        old_load, old_run = uia._load, uia._run
        try:
            uia._load = lambda: object()
            uia._run = lambda fn, timeout: (False, None)  # the program never answers
            uia._pw_cache.update(value=True, stamp=0.0, window=7, pending=False)
            self.assertTrue(uia.password_box(7, timeout=0.05))   # last known answer, no waiting
            self.assertTrue(uia.password_box(7, timeout=0))      # never waits at all
            self.assertFalse(uia.password_box(8, timeout=0.05))  # another window: not assumed to be a password box
        finally:
            uia._load, uia._run = old_load, old_run

    def test_password_check_is_never_asked_without_a_time_limit(self):
        self.assertIn("is_password_field(wait=0)", SRC)
        self.assertIn("_uia.password_box(int(window or 0), timeout=wait)", SRC)
        self.assertNotIn("_classic_password_box(window) or _uia_password_box()", SRC)
        self.assertIn("The key handler has been busy", SRC)

    def test_a_new_box_gets_its_own_words(self):
        self.assertIn("self._mini_words_stale = True", SRC)
        self.assertIn("if self._mini_words_stale:", SRC)

    def test_typed_letters_survive_a_search_bar_opening_its_list(self):
        self.assertIn("and time.monotonic() - self._click_t < 1.2):", SRC)
        self.assertIn("self._click_t = self._anchor_t", SRC)


class BoxMemory(unittest.TestCase):
    def make(self):
        import time as _t
        a = SRC.index("    def _box_id(self, field):")
        b = SRC.index("    def _check_focus_change(self):")
        ns = {"time": _t, "_swallowed": lambda: None}
        exec("class M:\n" + SRC[a:b], ns)
        m = ns["M"]()
        m._typing_window, m._box_memory, m._mini_box_id = 5, {}, None
        m.typed_buffer, m.prev_word_buffer, m.prev2_word_buffer, m._tail = "", "", "", ""
        m.all_suggestions = []

        class P:
            def predict(self, typed, prev_word="", limit=30, prev2_word=""):
                return [typed + "es", typed + "ou"]
        m.predictor = P()
        return m

    def test_a_letter_typed_in_one_box_is_still_there_on_return(self):
        m = self.make()
        box_a, box_b = (400, 300, 900, 380), (100, 40, 700, 70)
        m._mini_box_id = m._box_id(box_a)
        m.typed_buffer, m._tail = "y", "y"
        m._save_box_memory()                       # clicked into another box
        m.typed_buffer = m._tail = ""
        m._mini_box_id = m._box_id(box_b)
        m.typed_buffer, m._tail = "h", "h"         # typed there
        m._save_box_memory()
        m.typed_buffer = m._tail = ""
        self.assertTrue(m._load_box_memory(m._box_id(box_a)))   # back in the first box
        self.assertEqual((m.typed_buffer, m._tail, m.all_suggestions), ("y", "y", ["yes", "you"]))
        self.assertFalse(m._load_box_memory(m._box_id(box_a)))  # given back once
        self.assertTrue(m._load_box_memory(m._box_id(box_b)))   # the other box kept its own letters

    def test_old_memories_are_dropped_and_the_list_stays_small(self):
        m = self.make()
        for i in range(12):
            m._mini_box_id = (5, i, i, 0)
            m.typed_buffer = "a"
            m._save_box_memory()
        self.assertLessEqual(len(m._box_memory), 8)
        m._mini_box_id = (5, 99, 99, 0)
        m.typed_buffer = "q"
        m._save_box_memory()
        key = m._mini_box_id
        old = m._box_memory[key]
        m._box_memory[key] = old[:4] + (old[4] - 400,)
        self.assertFalse(m._load_box_memory(key))

    def test_strip_comes_back_wherever_a_person_can_type(self):
        self.assertIn("def foreground_is_shell():", SRC)
        self.assertIn("roomy = bool(field)", SRC)
        self.assertIn("self._mini_restore = True", SRC)


class StableFloatingStrip(unittest.TestCase):
    def test_word_refresh_follows_the_typing_but_ignores_small_wobbles(self):
        update = SRC[SRC.index("    def _update_mini(self):"):SRC.index("    def _mini_pos(self):")]
        self.assertIn("self._place_mini(fast_field=True)", update)
        self.assertIn("if window_now != self._typing_window:", update)
        place = SRC[SRC.index("    def _place_mini(self, fast_field=False):"):SRC.index("    def _move_mini(self, width, height, px, py):")]
        self.assertIn("a small wobble of the estimate: stay where the strip is", place)

    def test_follow_watchdog_does_not_chase_noisy_caret_estimates(self):
        follow = SRC[SRC.index("    def _mini_follow_tick(self):"):SRC.index("    def _tell_mini_visibility(self, visible):")]
        self.assertNotIn("self._place_mini()", follow)
        self.assertIn("Do not continuously chase caret estimates", follow)

    def test_mini_word_click_fires_on_completed_click(self):
        self.assertIn('lbl.bind("<ButtonRelease-1>", lambda e, l=lbl: self._insert_word(l.full_word))', SRC)

