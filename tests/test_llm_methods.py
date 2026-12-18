# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""The app's small helpers around the local model, run without a screen."""
import os
import sys
import tempfile
import textwrap
import threading
import types
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from dyslexia_app.llm import engine  # noqa: E402


def load():
    with open(os.path.join(HERE, "dyslexia_assistant.py"), encoding="utf-8") as f:
        src = f.read().replace("\r\n", "\n")
    a = src.index("    # ---- local AI model ----")
    b = src.index("    def _record_corrections(self")
    ns = {"os": os, "sys": sys, "subprocess": types.SimpleNamespace(Popen=lambda *a, **k: None), "threading": threading,
          "_swallowed": lambda: None, "app_data_dir": lambda: tempfile.gettempdir(), "_llm_engine": engine,
          "messagebox": types.SimpleNamespace(showwarning=lambda *a, **k: None)}
    exec("class M:\n" + textwrap.dedent(src[a:b]).replace("\n", "\n    ").join(["    ", ""]), ns)
    return ns["M"]


class FakeLlm:
    def __init__(self):
        self.unloaded = 0
        self.last_error = ""

    def rerank(self, words, cands, lang):
        return ["b", "a"]

    def unload(self):
        self.unloaded += 1

    def status(self):
        return "idle"

    def model_name(self):
        return "m.gguf"

    def warm_up(self):
        return ""

    def unload_if_idle(self, s):
        self.idle = s


class Var:
    def __init__(self, v):
        self.v = v

    def get(self):
        return self.v


class App(load()):
    def __init__(self):
        self.llm = FakeLlm()
        self.llm_on = True
        self.llm_rerank_on = True
        self.llm_enabled_var = Var(True)
        self.llm_rerank_var = Var(True)
        self.predictor = types.SimpleNamespace(language="da")
        self.saved = 0
        self._llm_status_setter = None
        self._grammar_ai_refresh = lambda: setattr(self, "refreshed", True)
        self.ui = types.SimpleNamespace(call=lambda fn: fn())
        self.root = types.SimpleNamespace(after=lambda *a: None)

    def _save_state_now(self):
        self.saved += 1

    def _tr(self, key, **kw):
        return key + str(sorted(kw))


class Methods(unittest.TestCase):
    def test_rerank_off_returns_none(self):
        app = App()
        self.assertEqual(app._llm_rerank(["x"], ["a", "b"]), ["b", "a"])
        app.llm_on = False
        self.assertIsNone(app._llm_rerank(["x"], ["a", "b"]))
        app.llm_on, app.llm_rerank_on = True, False
        self.assertIsNone(app._llm_rerank(["x"], ["a", "b"]))

    def test_toggle_off_unloads_and_saves(self):
        app = App()
        app.llm_enabled_var.v = False
        app._on_llm_toggled()
        self.assertFalse(app.llm_on)
        self.assertEqual(app.llm.unloaded, 1)
        self.assertEqual(app.saved, 1)
        self.assertTrue(app.refreshed)

    def test_folders_and_status(self):
        app = App()
        self.assertTrue(app._llm_folders()[0].endswith("llm_models"))
        self.assertIn("llm_status_idle", app._llm_status_text())

    def test_check_updates_status(self):
        app = App()
        shown = []
        app._llm_status_setter = lambda text=None: shown.append(text)
        app._llm_check()
        for t in threading.enumerate():
            if t.name == "llm-check":
                t.join(2)
        self.assertEqual(len(shown), 2)

    def test_idle_tick(self):
        app = App()
        app._llm_idle_tick()
        self.assertEqual(app.llm.idle, 600)


if __name__ == "__main__":
    unittest.main()
