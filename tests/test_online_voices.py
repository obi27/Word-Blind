# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later
"""Microsoft's online voices are off by default and only used when switched on (and Offline only is off)."""
import os
import re
import unittest

SRC = open(os.path.join(os.path.dirname(__file__), "..", "dyslexia_assistant.py"), encoding="utf-8").read()


class OnlineVoices(unittest.TestCase):
    def test_off_by_default(self):
        self.assertIn('"online_voices": False}', SRC)
        self.assertIn('self.online_voices_var = tk.BooleanVar(value=False)', SRC)
        self.assertIn('data.get("online_voices", False)', SRC)

    def test_gate_function(self):
        ns = {}
        code = re.search(r"def online_voices_allowed\(\):.*?\n\n\n", SRC, re.S).group(0)
        ns["NET_STATE"] = {"offline_only": False, "online_voices": False}
        exec(code, ns)
        f = ns["online_voices_allowed"]
        self.assertFalse(f())
        ns["NET_STATE"]["online_voices"] = True
        self.assertTrue(f())
        ns["NET_STATE"]["offline_only"] = True
        self.assertFalse(f())

    def test_edge_only_behind_gate(self):
        for m in re.finditer(r"self\._synth_edge\(", SRC):
            before = SRC[max(0, m.start() - 400):m.start()]
            if "def _synth_edge" in before.splitlines()[-1] if before else False:
                continue
            self.assertTrue("online_voices_allowed()" in before or "not online_voices_allowed()" in before,
                            "edge-tts used without the gate")


if __name__ == "__main__":
    unittest.main()
