# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Pieces of the windows run with stand-in widgets: practice game, Improve Text, hover, settings groups, wizard buttons."""
import os
import re
import sys
import textwrap
import types
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
SRC = open(os.path.join(HERE, "dyslexia_assistant.py"), encoding="utf-8").read().replace("\r\n", "\n")


def between(start, end):
    return SRC[SRC.index(start):SRC.index(end, SRC.index(start))]


class W:
    registry = []

    def __init__(self, parent=None, **kw):
        self.kw = dict(kw)
        self.parent = parent
        self.packed = False
        self.children = []
        self.items = []
        self.cmd = kw.get("command")
        self.text_value = kw.get("text", "")
        if parent is not None and hasattr(parent, "children"):
            parent.children.append(self)
        W.registry.append(self)

    def pack(self, **k):
        self.packed = True
        self.pack_opts = k

    def pack_forget(self):
        self.packed = False

    def config(self, **k):
        self.kw.update(k)
        if "text" in k:
            self.text_value = k["text"]

    configure = config

    def cget(self, key):
        return self.kw.get(key, "")

    def winfo_children(self):
        return list(self.children)

    def destroy(self):
        if self.parent is not None and self in self.parent.children:
            self.parent.children.remove(self)

    def winfo_exists(self):
        return True

    def delete(self, *a):
        self.items = []
        self.value = ""

    def insert(self, _i, t):
        self.items.append(t)
        self.value = t

    def get(self):
        return getattr(self, "value", "")

    def curselection(self):
        return ()

    def current(self):
        return 0

    def bind(self, event, fn):
        self.__dict__.setdefault("bound", {})[event] = fn

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return lambda *a, **k: None


class Var:
    def __init__(self, value=None):
        self.v = value

    def get(self):
        return self.v

    def set(self, v):
        self.v = v


TK = types.SimpleNamespace(Frame=W, Label=W, Button=W, Checkbutton=W, Radiobutton=W, Listbox=W, Entry=W, Toplevel=W,
                           Canvas=W, BooleanVar=Var, StringVar=Var, TclError=Exception, END="end")


@unittest.skipUnless("IMPROVE_EN = [" in SRC, "this edition has no Improve Text")
class Improve(unittest.TestCase):
    def setUp(self):
        code = textwrap.dedent(between("        IMPROVE_EN = [", "        def delete_grammar_text():"))
        self.history = {"improve_pass_count": 0, "cursor": -1, "entries": []}
        self.pushed = []
        self.status = W()
        self.source = ["I think that it was very good and a lot of kids came."]
        ns = dict(re=re, history_state=self.history, grammar_status_lbl=self.status,
                  _get_active_grammar_source=lambda: self.source[0],
                  g_lang_var=Var("English"), _local_grammar_and_spelling_fix=lambda t, m: (t, []),
                  _push_history_entry=lambda text, status, is_preview=False: self.pushed.append((text, status)),
                  self=types.SimpleNamespace(_tr=lambda k, **kw: k + str(kw)))
        exec(code, ns)
        self.ns = ns

    def test_each_press_is_a_new_option(self):
        for _ in range(4):
            self.ns["run_improve_text"]()
        texts = [t for t, _s in self.pushed]
        self.assertEqual(len(set(texts)), 4)
        self.assertIn("1", self.pushed[0][1])
        self.assertTrue(texts[0].startswith("I believe that") or texts[0].startswith("I believe"))

    def test_cycles_and_keeps_the_source(self):
        n = len(self.ns["_improve_variants"](self.source[0], "English"))
        self.assertGreater(n, 3)
        for _ in range(n + 1):
            self.ns["run_improve_text"]()
            self.source[0] = self.pushed[-1][0]   # the box is empty: the text on show is read back
            self.history["improve_last"] = self.pushed[-1][0]
        self.assertEqual(self.pushed[0][0], self.pushed[n][0])  # went round to the first option again

    def test_danish(self):
        v = self.ns["_improve_variants"]("Det er meget godt og jeg tror jeg kan.", "Dansk")
        self.assertTrue(any("rigtig godt" in t for t, _n in v))

    def test_capital_kept(self):
        v = self.ns["_improve_variants"]("Very good work.", "English")
        self.assertTrue(v[0][0].startswith("Great"))

    def test_nothing_to_improve(self):
        self.source[0] = "Plain."
        self.ns["run_improve_text"]()
        self.assertEqual(self.pushed, [])
        self.assertIn("improve_none", self.status.cget("text"))


class Hover(unittest.TestCase):
    def test_colours_change_and_come_back(self):
        code = textwrap.dedent(between("    def _install_hover(self):", "    # ---- Word Blind in the Windows Start menu ----"))
        bound = {}
        root = types.SimpleNamespace(bind_class=lambda cls, ev, fn, add=None: bound.setdefault((cls, ev), fn))
        ns = {"tk": types.SimpleNamespace(TclError=Exception)}
        exec("class A:\n" + textwrap.indent(code, "    "), ns)
        app = ns["A"]()
        app.root = root

        class Btn(W):
            def winfo_rgb(self, c):
                n = int(c[1:], 16)
                return ((n >> 16) * 257, ((n >> 8) & 255) * 257, (n & 255) * 257)
        app._install_hover()
        self.assertEqual(sorted(k[0] for k in bound), ["Button", "Button", "Checkbutton", "Checkbutton", "Radiobutton", "Radiobutton"])
        light, dark = Btn(bg="#E0F2FE", state="normal", cursor=""), Btn(bg="#0F172A", state="normal", cursor="")
        for b, original in ((light, "#E0F2FE"), (dark, "#0F172A")):
            bound[("Button", "<Enter>")](types.SimpleNamespace(widget=b))
            self.assertNotEqual(b.cget("bg"), original)
            self.assertEqual(b.cget("cursor"), "hand2")
            bound[("Button", "<Leave>")](types.SimpleNamespace(widget=b))
            self.assertEqual(b.cget("bg"), original)
        off = Btn(bg="#E0F2FE", state="disabled", cursor="")
        bound[("Button", "<Enter>")](types.SimpleNamespace(widget=off))
        self.assertEqual(off.cget("bg"), "#E0F2FE")
        # the program changed the colour while the mouse was over it: leaving must not undo that
        b = Btn(bg="#E0F2FE", state="normal", cursor="x")
        bound[("Button", "<Enter>")](types.SimpleNamespace(widget=b))
        b.config(bg="#059669")
        bound[("Button", "<Leave>")](types.SimpleNamespace(widget=b))
        self.assertEqual(b.cget("bg"), "#059669")


class Groups(unittest.TestCase):
    def test_every_card_is_in_a_category_and_toggles(self):
        code = textwrap.dedent(between("        # --- Categories: press a heading", "        def refresh_settings_texts():"))
        names = ["card_theme", "card_voice", "card_mini", "card_helpers", "card_vocab"]
        cards = {n: W() for n in names}
        extras = []
        for key in ("sec_suggest", "sec_bar", "sec_reader", "sec_data", "sec_comfort", "sec_llm", "sec_privacy", "sec_typing"):
            c = W()
            c._key = key
            extras.append(c)
        every = list(cards.values()) + extras
        body = types.SimpleNamespace(pack_slaves=lambda: every)
        me = types.SimpleNamespace(_tr=lambda k: k)
        ns = dict(tk=TK, body=body, is_dark=False, self=me, **cards)
        exec(code, ns)
        heads = [w for w in W.registry if w.kw.get("font") == ("Segoe UI", 12, "bold") and w.packed]
        wanted = ["cat_reading", "cat_appearance", "cat_dictation", "cat_words", "cat_notepad", "cat_other"]
        if "sec_llm" not in SRC:   # editions without the AI helper have nothing under Notepad
            wanted.remove("cat_notepad")
            cat_defs_keys = None
        self.assertEqual([h.text_value.split()[-1] for h in heads], wanted)
        shown = [c for c in every if c.packed]   # Settings opens with every section closed
        self.assertEqual(shown, [])
        ns["_toggle_cat"]("cat_reading")
        shown = [c for c in every if c.packed]
        self.assertEqual(set(id(c) for c in shown), {id(cards["card_voice"]), id(extras[2])})
        ns["_toggle_cat"]("cat_appearance")  # theme, icons-only, mini mode and reading comfort live here now
        self.assertTrue(cards["card_theme"].packed and cards["card_mini"].packed and extras[1].packed and extras[4].packed)
        ns["_toggle_cat"]("cat_other")
        self.assertTrue(extras[3].packed and extras[6].packed)
        self.assertEqual(extras[5].packed, "sec_llm" not in SRC)  # the AI card goes to Notepad, or Other without it
        ns["_toggle_cat"]("cat_reading")
        self.assertFalse(cards["card_voice"].packed)
        # nothing is lost: all cards are in exactly one category
        self.assertEqual(sum(len(v) for v in ns["cat_cards"].values()), len(every))


class Practice(unittest.TestCase):
    def setUp(self):
        W.registry = []
        code = textwrap.dedent(between("    def open_practice_game(self):", "# =====================================================================\n# 5. FLOATING"))
        self.store = {"halvleg": {"count": 2, "streak": 0}, "hinanden": {"count": 1, "streak": 3}}
        pr = types.SimpleNamespace(predict=lambda prefix, limit=12: ["halvleg", "halvdel", "halvt", "halv"])
        me = types.SimpleNamespace(
            _practice_win=None, words_popup=None, language_var=Var("da"), tricky_words={"da": self.store, "en": {}},
            comfort={"bg": "x", "letter": "normal", "font": "Verdana"}, root=W(), predictor=pr,
            _tr=lambda k, **kw: k, _is_dark=lambda: False, _comfort_font_family=lambda: "Verdana",
            _say=lambda *a: None, _save_state_now=lambda: None)
        me.root.winfo_x = lambda: 0
        me.root.winfo_y = lambda: 0
        ns = dict(tk=TK, COMFORT_BACKGROUNDS={"x": None}, space_letters=lambda w, l: w, find_confusable=lambda w, l: None,
                  pick_round=lambda s: sorted(s), score_answer=lambda s, w, a: w == a, add_tricky_word=lambda s, w: s.update({w: {"count": 1, "streak": 0}}),
                  _syllable_splitter=types.SimpleNamespace(split_text=lambda w, lang: w), _swallowed=lambda: None)
        exec("class A:\n" + textwrap.indent(code, "    "), ns)
        self.app = ns["A"]()
        for k, v in me.__dict__.items():
            setattr(self.app, k, v)
        self.app.open_practice_game()
        self.listbox = [w for w in W.registry if isinstance(w, W) and w.kw.get("activestyle") == "none"][0]

    def test_words_are_hidden_in_the_list(self):
        listed = self.listbox.items
        self.assertEqual(len(listed), 2)
        for line in listed:
            self.assertNotIn("halvleg", line)
            self.assertNotIn("hinanden", line)
        self.assertTrue(any(line.startswith("h•••••••") or "•" in line for line in listed))
        self.assertIn("(2×)", listed[0])

    def test_words_can_be_shown_between_rounds(self):
        show = [w for w in W.registry if w.kw.get("variable") is not None and w.kw.get("text") == "practice_show"][0]
        show.kw["variable"].set(True)
        show.cmd()
        self.assertIn("halvleg  (2×)", self.listbox.items)

    def test_recommendations_for_a_new_word(self):
        entries = [w for w in W.registry if "<KeyRelease>" in w.__dict__.get("bound", {})]
        add_entry = entries[0]
        add_entry.value = "halv"
        W.registry = []
        add_entry.bound["<KeyRelease>"]()
        buttons = [w.kw["text"] for w in W.registry if w.kw.get("text") in ("halvdel", "halvt", "halvleg")]
        self.assertEqual(buttons, ["halvleg", "halvdel", "halvt"])


if __name__ == "__main__":
    unittest.main()
