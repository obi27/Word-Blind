# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Run with:  python -m unittest discover tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dyslexia_app.audio.mixed import mix_languages, find_groups, accept, split_token  # noqa: E402
from dyslexia_app.ui.geometry import place_inline, follow_caret, typed_columns, fit_font_size  # noqa: E402

DANISH = {"vi", "holder", "et", "i", "morgen", "om", "vores", "jeg", "sender", "en", "har"}
ENGLISH = {"meeting", "deadline", "machine", "learning", "thank", "you", "update"}


def da(word):
    return word.lower() in DANISH


def en(word):
    return word.lower() in ENGLISH


def words(*tokens):
    return [(t, i * 0.5, i * 0.5 + 0.4, 0.9) for i, t in enumerate(tokens)]


class MixedDictation(unittest.TestCase):
    def test_token_parts(self):
        self.assertEqual(split_token(" meeting,"), (" ", "meeting", ","))

    def test_english_word_written_by_ear_is_fixed(self):
        heard = words(" Vi", " holder", " et", " mieting", " i", " morgen.")
        out = mix_languages(heard, lambda s, e: "Meeting.", da, en)
        self.assertEqual(out, "Vi holder et meeting i morgen.")

    def test_only_the_odd_word_is_heard_again(self):
        asked = []
        heard = words(" Vi", " holder", " et", " mieting,", " i", " morgen")
        mix_languages(heard, lambda s, e: asked.append((s, e)) or "meeting", da, en)
        self.assertEqual(asked, [(1.5, 1.9)])

    def test_punctuation_is_kept(self):
        heard = words(" Vi", " har", " en", " dedlain,", " i", " morgen")
        self.assertEqual(mix_languages(heard, lambda s, e: "deadline", da, en), "Vi har en deadline, i morgen")

    def test_two_words_side_by_side(self):
        heard = words(" Vi", " har", " mashin", " lørning", " i", " morgen")
        self.assertEqual(find_groups(heard, da, en), [[2, 3]])
        out = mix_languages(heard, lambda s, e: "Machine learning", da, en)
        self.assertEqual(out, "Vi har machine learning i morgen")

    def test_made_up_answer_is_refused(self):
        heard = words(" Vi", " holder", " mødelokale", " i", " morgen")
        self.assertEqual(mix_languages(heard, lambda s, e: "Thank you.", da, en), "Vi holder mødelokale i morgen")
        self.assertFalse(accept("mødelokale", "thank you", en))

    def test_correct_words_and_names_are_untouched(self):
        heard = words(" Vi", " holder", " meeting", " om", " Mikkelsen")
        calls = []
        out = mix_languages(heard, lambda s, e: calls.append(1) or "x", da, en)
        self.assertEqual((out, calls), ("Vi holder meeting om Mikkelsen", []))


class MiniPlace(unittest.TestCase):
    AREA = (0, 0, 1000, 800)

    def test_below_the_line_never_on_the_text(self):
        x, y = place_inline(100, 200, 220, 150, 26, self.AREA)
        self.assertEqual((x, y), (96, 226))
        self.assertGreaterEqual(y, 220)  # starts under the line being typed

    def test_at_the_right_edge_it_stays_inside_and_below(self):
        self.assertEqual(place_inline(950, 200, 220, 150, 26, self.AREA), (850, 226))

    def test_above_the_line_when_there_is_no_room_below(self):
        x, y = place_inline(100, 770, 790, 150, 26, self.AREA)
        self.assertEqual(y, 770 - 26 - 6)

    def test_always_inside_the_screen(self):
        x, y = place_inline(990, 2, 20, 150, 26, self.AREA)
        self.assertTrue(0 <= x <= 850 and 0 <= y <= 774)



class MiniWordsFollowTyping(unittest.TestCase):
    """The mini words must move along while a long word is typed, even when the program's cursor stands still."""

    def test_stuck_cursor_moves_with_each_letter(self):
        state, first = follow_caret(None, (100, 40, 60), 0)
        self.assertEqual(first, (100, 40, 60))
        state, later = follow_caret(state, (100, 40, 60), 6)  # six more letters, same reported cursor
        self.assertEqual(later, (160, 40, 60))
        state, back = follow_caret(state, (100, 40, 60), 5)   # one letter erased
        self.assertEqual(back, (150, 40, 60))

    def test_moving_cursor_is_believed(self):
        state, _ = follow_caret(None, (100, 40, 60), 0)
        state, now = follow_caret(state, (127, 40, 60), 3)
        self.assertEqual(now, (127, 40, 60))
        state, now = follow_caret(state, (127, 40, 60), 5)    # not refreshed yet: 9 pixels a letter was learnt
        self.assertEqual(now, (145, 40, 60))

    def test_new_line_starts_again(self):
        state, _ = follow_caret(None, (100, 40, 60), 0)
        state, now = follow_caret(state, (100, 80, 100), 9)
        self.assertEqual(now, (100, 80, 100))

    def test_unknown_cursor_stays_unknown(self):
        self.assertEqual(follow_caret(None, None, 4), (None, None))

    def test_letters_are_counted_across_words(self):
        cols = typed_columns(0, 1, 4)                                    # "w" -> "what"
        self.assertEqual(cols, 3)
        cols = typed_columns(cols, 4, 0, new_word=True, finished_len=4)  # space after "what"
        self.assertEqual(cols, 4)
        cols = typed_columns(cols, 0, 3)                                 # "sys"
        self.assertEqual(cols, 7)
        # "sys" replaced by the suggestion "system" and its space
        self.assertEqual(typed_columns(cols, 3, 0, new_word=True, finished_len=6), 11)

class ButtonLabel(unittest.TestCase):
    @staticmethod
    def measure(text, size):
        return len(text) * size * 0.75

    def test_short_word_keeps_normal_size(self):
        self.assertEqual(fit_font_size("Read", 54, self.measure), 9)

    def test_long_word_gets_smaller_until_it_fits(self):
        size = fit_font_size("Listening", 54, self.measure)
        self.assertLess(size, 9)
        self.assertLessEqual(self.measure("Listening", size), 54)

    def test_never_smaller_than_the_smallest_size(self):
        self.assertEqual(fit_font_size("A very long button word", 54, self.measure), 6)


if __name__ == "__main__":
    unittest.main()
