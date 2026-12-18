# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""The word list's re-ordering hook, run without a screen."""
import os
import threading
import time
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START = "    # ---- re-ordering the list with the local model (Pro) ----"
END = "    def _build_popup_ui(self):"


def load():
    with open(os.path.join(HERE, "dyslexia_assistant.py"), encoding="utf-8") as f:
        src = f.read().replace("\r\n", "\n")
    body = src[src.index(START):src.index(END)]
    ns = {"threading": threading, "_swallowed": lambda: None}
    exec("class Hook:\n" + body, ns)
    return ns["Hook"]


class Win:
    def __init__(self):
        self.jobs = []

    def after(self, ms, fn=None, *args):
        self.jobs.append((fn, args))
        return len(self.jobs)

    def after_cancel(self, _id):
        pass

    def run_all(self, rounds=20):
        for _ in range(rounds):
            jobs, self.jobs = self.jobs, []
            if not jobs:
                return
            for fn, args in jobs:
                fn(*args)
            time.sleep(0.01)


class Popup(load()):
    def __init__(self, reranker):
        self.reranker = reranker
        self._closing = False
        self._sentence_words = ["i", "went", "to"]
        self._rerank_gen = 0
        self._rerank_timer = None
        self._rerank_out = None
        self.prev_word_buffer = "the"
        self.all_suggestions = ["house", "horse", "hospital", "x"]
        self.win = Win()
        self.refreshed = 0

    def _refresh_list(self):
        self.refreshed += 1

    def _update_mini(self):
        pass


class Hook(unittest.TestCase):
    def test_reorders_when_the_answer_arrives(self):
        calls = []

        def rerank(words, shown):
            calls.append(words)
            return ["hospital", "house", "horse", "x"]
        p = Popup(rerank)
        p._queue_rerank()
        p.win.run_all()
        self.assertEqual(p.all_suggestions, ["hospital", "house", "horse", "x"])
        self.assertEqual(calls[0], ["i", "went", "to", "the"])
        self.assertEqual(p.refreshed, 1)

    def test_stale_answer_is_dropped(self):
        p = Popup(lambda w, s: ["hospital", "house", "horse", "x"])
        p._queue_rerank()
        fn, args = p.win.jobs.pop()
        fn(*args)  # the timer fires: the request starts
        p._queue_rerank()      # the person typed again before the answer came
        p.win.jobs = [j for j in p.win.jobs if j[0].__name__ != "_start_rerank"]  # still typing: no new request yet
        p.win.run_all()
        self.assertEqual(p.all_suggestions[0], "house")

    def test_changed_list_is_not_touched(self):
        p = Popup(lambda w, s: ["hospital", "house", "horse", "x"])
        p._queue_rerank()
        fn, args = p.win.jobs.pop()
        fn(*args)
        p.all_suggestions = ["other", "list", "now", "x"]
        p.win.run_all()
        self.assertEqual(p.all_suggestions, ["other", "list", "now", "x"])

    def test_invented_words_are_refused(self):
        p = Popup(lambda w, s: ["hospital", "house", "invented", "x"])
        p._queue_rerank()
        p.win.run_all()
        self.assertEqual(p.all_suggestions, ["house", "horse", "hospital", "x"])

    def test_none_and_errors_change_nothing(self):
        for fn in (lambda w, s: None, lambda w, s: 1 / 0):
            p = Popup(fn)
            p._queue_rerank()
            p.win.run_all()
            self.assertEqual(p.all_suggestions, ["house", "horse", "hospital", "x"])

    def test_new_sentence_forgets_the_words(self):
        p = Popup(lambda w, s: None)
        p.prev_word_buffer = ""
        p._queue_rerank()
        self.assertEqual(p._sentence_words, [])
        self.assertEqual(p.win.jobs, [])

    def test_no_reranker_is_off(self):
        p = Popup(None)
        p._queue_rerank()
        self.assertEqual(p.win.jobs, [])


if __name__ == "__main__":
    unittest.main()
