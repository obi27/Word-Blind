# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import tkinter as tk
except Exception:  # pragma: no cover
    tk = None


@unittest.skipIf(tk is None or not os.environ.get("DISPLAY"), "needs a screen")
class DragOrderTests(unittest.TestCase):
    def setUp(self):
        from dyslexia_app.core import preferences as p
        from dyslexia_app.ui.dragorder import DragOrderList
        self.p = p
        self.root = tk.Tk()
        self.seen = []
        self.lst = DragOrderList(self.root, list(p.TAB_KEYS), lambda k: k.upper(), self.seen.append, p.move_tab,
                                 "#ffffff", "#000000", "#cccccc", "#0284c7")
        self.lst.pack()
        self.root.update()

    def tearDown(self):
        self.root.destroy()

    def test_drag_first_row_to_the_bottom(self):
        row = self.lst._rows["note"]
        last = self.lst._rows["dict"]
        self.lst._start("note")
        ev = type("E", (), {"y_root": last.winfo_rooty() + last.winfo_height() + 5})()
        self.lst._motion(ev)
        self.lst._finish()
        self.assertEqual(self.lst.order, ["todo", "grammar", "dict", "note"])
        self.assertEqual(self.seen[-1], ["todo", "grammar", "dict", "note"])

    def test_no_change_reports_nothing(self):
        self.lst._start("todo")
        ev = type("E", (), {"y_root": self.lst._rows["todo"].winfo_rooty() + 2})()
        self.lst._motion(ev)
        self.lst._finish()
        self.assertEqual(self.seen, [])

    def test_arrow_and_reset(self):
        self.lst._press_arrow("note", 1)
        self.root.update()
        self.assertEqual(self.seen[-1], ["todo", "note", "grammar", "dict"])
        self.lst.set_order(list(self.p.TAB_KEYS))
        self.assertEqual(self.lst.order, list(self.p.TAB_KEYS))
