# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Checks for: the mini strip staying with the box in our own windows, the theme following the computer,
only-the-logo mini mode and the smooth scrolling in the settings."""
import os
import re
import types
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = open(os.path.join(HERE, "dyslexia_assistant.py"), encoding="utf-8").read()


def method_source(name, cls_marker):
    start = SRC.index("    def %s(self" % name, SRC.index(cls_marker))
    end = SRC.index("\n    def ", start + 10)
    body = SRC[start:end]
    import textwrap
    return textwrap.dedent(body)


class OwnCaret(unittest.TestCase):
    def test_caret_comes_from_the_focused_entry(self):
        try:
            import tkinter as tk
            from tkinter import ttk
            root = tk.Tk()
        except Exception:
            self.skipTest("needs a screen")
        try:
            ns = {"tk": tk, "ttk": ttk}
            exec(method_source("_own_caret", "class FloatingWordSuggestionsPopup"), ns)
            entry = tk.Entry(root)
            entry.pack()
            entry.insert(0, "hello")
            root.update()
            entry.focus_force()
            root.update()
            fake = types.SimpleNamespace(win=root, _own_input_widget=lambda: entry)
            got = ns["_own_caret"](fake)
            self.assertIsNotNone(got)
            x, top, bottom = got
            self.assertGreaterEqual(x, entry.winfo_rootx())
            self.assertGreater(bottom, top)
        finally:
            root.destroy()

    def test_pointer_is_not_followed_inside_our_windows(self):
        self.assertIn("elif caret is None and self._mini_last_caret:", SRC)


class ClicksOnButtons(unittest.TestCase):
    def test_a_click_must_land_in_a_text_box_to_move_the_strip(self):
        self.assertIn("self._verify_click(x, y)", SRC)
        start = SRC.index("    def _click_checked(self")
        body = SRC[start:SRC.index("    def _after_click", start)]
        self.assertIn("if not inside and self._caret() is None:\n            return", body)

    def test_logo_only_bar_keeps_the_logo_clear_of_the_handle(self):
        self.assertIn("self._draw_toolbar_logo(cur_x if logo_only else cur_x - 14", SRC)


class ThemeFollows(unittest.TestCase):
    def test_start_and_switch(self):
        self.assertIn("self.theme_follow_var.set(False)  # a choice made by hand stays", SRC)
        self.assertIn('"theme_follow": bool(self.theme_follow_var.get())', SRC)
        self.assertIn('data.get("theme_follow", True)', SRC)

    def test_reads_windows_setting(self):
        self.assertIn("AppsUseLightTheme", SRC)


class LogoOnly(unittest.TestCase):
    def test_option_exists_and_hides_buttons(self):
        self.assertIn('"mini_logo_only": bool(self.mini_logo_only_var.get())', SRC)
        start = SRC.index("    def _rebuild_mini_toolbar(self):")
        end = SRC.index("    def toggle_mini_mode", start)
        body = SRC[start:end]
        self.assertIn("selected_keys = []", body)
        self.assertIn("show_brand = True", body)


class Scrolling(unittest.TestCase):
    def test_wheel_is_bound_for_the_whole_window_and_is_smooth(self):
        self.assertIn('s_canvas.winfo_toplevel().bind("<MouseWheel>", _on_wheel, add="+")', SRC)
        self.assertIn("yview_moveto", SRC)
        self.assertNotIn('s_canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")', SRC)


if __name__ == "__main__":
    unittest.main()
