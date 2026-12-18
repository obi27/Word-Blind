# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Runs the grammar tool's AI part without a screen: the source between two markers is executed with stand-in widgets."""
import os
import sys
import textwrap
import types
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from dyslexia_app.llm import engine, textdiff  # noqa: E402

START = "        # --- AI helper (Pro): Fix with AI and Rewrite."
END = "        # --- Tab 4: Dictionary ---"


class Widget:
    def __init__(self, *a, **k):
        self.config_calls = []

    def __getattr__(self, name):
        return lambda *a, **k: None

    def winfo_children(self):
        return []

    def current(self, *a):
        return 0

    def config(self, **k):
        self.config_calls.append(k)

    configure = config


class Output(Widget):
    def __init__(self):
        super().__init__()
        self.text = ""

    def delete(self, *a):
        self.text = ""

    def insert(self, _i, t):
        self.text = t

    def winfo_exists(self):
        return True


class SyncThread:
    def __init__(self, target, daemon=None, name=None):
        self.target = target

    def start(self):
        self.target()


class Block(unittest.TestCase):
    def setUp(self):
        src = open(os.path.join(HERE, "dyslexia_assistant.py"), encoding="utf-8").read().replace("\r\n", "\n")
        code = textwrap.dedent(src[src.index(START):src.index(END)])
        tk = types.SimpleNamespace(Frame=Widget, Label=Widget, Button=Widget, Canvas=Widget, TclError=Exception,
                                   END="end")
        ttk = types.SimpleNamespace(Combobox=Widget, Scrollbar=Widget)
        self.out = Output()
        self.status = Widget()
        self.history = {"entries": [], "cursor": -1}
        self.recorded = []
        self.llm_reply = "I have a dog and he is the best friend that I have."
        me = types.SimpleNamespace()
        me.llm_on = True
        me._tr = lambda key, **kw: key + str(kw)
        me.ui = types.SimpleNamespace(call=lambda fn, *a: fn(*a))
        me._record_corrections = lambda src, labels, mode: self.recorded.append(labels)
        me._llm_status_text = lambda: "STATUS"
        me._grammar_ai_refresh = None
        me.offers = []
        me._llm_offer_enable = lambda: me.offers.append("enable")
        me._llm_offer_download = lambda: me.offers.append("download")
        me.llm = types.SimpleNamespace(
            status=lambda: "ready", last_error="",
            fix_grammar=lambda text, lang: self.llm_reply,
            rewrite=lambda text, lang, mode: self.llm_reply)
        self.me = me
        ns = dict(tk=tk, ttk=ttk, threading=types.SimpleNamespace(Thread=SyncThread), _llm_engine=engine,
                  _textdiff=textdiff, grammar_tab=Widget(), tab_bg="#000", is_dark=True, muted_fg="#888",
                  tab_fg="#fff", g_btn_row=Widget(), confuse_row=Widget(), history_state=self.history,
                  grammar_output=self.out, grammar_status_lbl=self.status, self=me,
                  _get_active_grammar_source=lambda: "I has a dog and he is the best friend that I have.",
                  g_lang_var=types.SimpleNamespace(get=lambda: "English"),
                  _local_grammar_and_spelling_fix=lambda t, m: (t, []))

        def push(text, status, is_preview=False):
            self.history["entries"].append({"text": text, "status": status, "is_preview": is_preview})
            self.history["cursor"] = len(self.history["entries"]) - 1
            self.out.text = text
            ns["_ai_show"](None)
        ns["_push_history_entry"] = push
        exec(code, ns)
        self.ns = ns

    def test_fix_shows_changes_and_each_can_be_undone(self):
        self.ns["_run_ai"]("fix")
        self.assertEqual(self.out.text, "I have a dog and he is the best friend that I have.")
        state = self.ns["ai_cur"][0]
        self.assertEqual(len(state["hunks"]), 1)
        self.assertEqual(self.recorded, [["has → have"]])
        self.ns["_toggle_ai_change"](0)
        self.assertEqual(self.out.text, "I has a dog and he is the best friend that I have.")
        self.assertEqual(self.history["entries"][-1]["text"], self.out.text)
        self.ns["_toggle_ai_change"](0)
        self.assertEqual(self.out.text, "I have a dog and he is the best friend that I have.")

    def test_two_changes_undo_one(self):
        self.llm_reply = "I have a dog and he is the best friend that I've."
        self.ns["_run_ai"]("fix")
        self.assertEqual(len(self.ns["ai_cur"][0]["hunks"]), 2)
        self.ns["_toggle_ai_change"](1)
        self.assertEqual(self.out.text, "I have a dog and he is the best friend that I have.")

    def test_nothing_to_change(self):
        self.llm_reply = "I has a dog and he is the best friend that I have."
        self.ns["_run_ai"]("fix")
        self.assertEqual(self.history["entries"], [])
        self.assertIn("ai_none", self.status.config_calls[-1]["text"])

    def test_model_failure_leaves_text(self):
        self.llm_reply = None
        self.ns["_run_ai"]("fix")
        self.assertEqual(self.history["entries"], [])
        self.assertIn("ai_failed", self.status.config_calls[-1]["text"])

    def test_off_offers_to_turn_on(self):
        self.me.llm_on = False
        self.ns["_run_ai"]("fix")
        self.assertEqual(self.me.offers, ["enable"])
        self.assertEqual(self.history["entries"], [])

    def test_off_then_accepted_runs(self):
        self.me.llm_on = False
        self.me._llm_offer_enable = lambda: setattr(self.me, "llm_on", True)
        self.ns["_run_ai"]("fix")
        self.assertEqual(len(self.history["entries"]), 1)

    def test_missing_model_offers_download(self):
        self.me.llm.status = lambda: "no_model"
        self.ns["_run_ai"]("fix")
        self.assertEqual(self.me.offers, ["download"])
        self.assertEqual(self.history["entries"], [])

    def test_other_problem_shows_status(self):
        self.me.llm.status = lambda: "no_runtime"
        self.ns["_run_ai"]("fix")
        self.assertEqual(self.status.config_calls[-1]["text"], "STATUS")

    def test_rewrite_is_sentence_changes(self):
        self.ns["_get_active_grammar_source"] = lambda: "Give me the money. Thanks."
        self.llm_reply = "Could you please send me the money? Thanks."
        self.ns["_run_ai"]("rewrite")
        self.assertEqual(self.out.text, "Could you please send me the money? Thanks.")
        self.assertTrue(self.history["entries"][-1]["is_preview"])
        self.ns["_toggle_ai_change"](0)
        self.assertEqual(self.out.text, "Give me the money. Thanks.")

    def test_busy_blocks_second_click(self):
        self.ns["ai_busy"][0] = True
        self.ns["_run_ai"]("fix")
        self.assertEqual(self.history["entries"], [])


if __name__ == "__main__":
    unittest.main()
