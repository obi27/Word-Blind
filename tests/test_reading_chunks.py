# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""How a text is cut into pieces for the voice: the first piece must be short so the sound starts sooner."""
import os
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load():
    with open(os.path.join(HERE, "dyslexia_assistant.py"), encoding="utf-8") as f:
        src = f.read().replace("\r\n", "\n")
    a = src.index("_ABBREVIATIONS = ") if "\n_ABBREVIATIONS = " not in src else src.index("\n_ABBREVIATIONS = ") + 1
    b = src.index("def _speech_key(")
    ns = {}
    exec(src[a:b], ns)
    return ns["split_reading_chunks"], ns["split_first_chunk"]


class Chunks(unittest.TestCase):
    def setUp(self):
        self.split, self.first = load()

    def test_long_first_sentence_is_cut_at_a_comma(self):
        text = ("When the weather is nice and the sun is out, we like to walk to the old harbour and watch the boats "
                "come in. Then we go home.")
        words, chunks = self.split(text)
        self.assertEqual(len(chunks), 3)
        self.assertTrue(words[chunks[0][1] - 1].endswith(","))
        self.assertEqual(chunks[0][0], 0)
        self.assertEqual(chunks[-1][1], len(words))

    def test_pieces_cover_all_words_without_gaps(self):
        text = "A very long sentence without any comma that just keeps going and going and going until it is far past one hundred letters long. Short one."
        words, chunks = self.split(text)
        self.assertEqual(chunks[0][0], 0)
        for (a, b), (c, d) in zip(chunks, chunks[1:]):
            self.assertEqual(b, c)
        self.assertEqual(chunks[-1][1], len(words))
        first_len = sum(len(w) + 1 for w in words[chunks[0][0]:chunks[0][1]])
        self.assertLess(first_len, 130)

    def test_short_sentences_stay_as_they_are(self):
        words, chunks = self.split("Hello there. How are you today?")
        self.assertEqual(chunks, [(0, 2), (2, 6)])

    def test_tiny_remainder_is_not_split_off(self):
        words, chunks = self.split("This is a sentence of moderate length that stops, soon.")
        self.assertEqual(len(chunks), 1)

    def test_empty(self):
        self.assertEqual(self.split("   "), ([], []))


if __name__ == "__main__":
    unittest.main()
