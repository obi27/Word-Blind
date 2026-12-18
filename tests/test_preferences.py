# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dyslexia_app.core import preferences as p  # noqa: E402


class FakeReg:
    HKEY_CURRENT_USER = 1
    KEY_READ = 1
    KEY_SET_VALUE = 2
    REG_SZ = 1
    store = {}

    class Key:
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def OpenKey(self, *a): return self.Key()
    def QueryValueEx(self, key, name):
        if name not in self.store: raise FileNotFoundError
        return self.store[name], 1
    def SetValueEx(self, key, name, _r, _t, value): self.store[name] = value
    def DeleteValue(self, key, name):
        if name not in self.store: raise FileNotFoundError
        del self.store[name]


class Preferences(unittest.TestCase):
    def test_highlight_follows_dark_mode_and_falls_back(self):
        self.assertEqual(p.highlight_colours("yellow", False)[0], "#FDE047")
        self.assertEqual(p.highlight_colours("yellow", True)[0], "#CA8A04")
        self.assertEqual(p.highlight_colours("nonsense", False)[0], "#6EE7B7")

    def test_startup_command(self):
        self.assertEqual(p.startup_command(True, r"C:\A\app.exe", "x.py"), '"C:\\A\\app.exe"')
        cmd = p.startup_command(False, os.path.join("C:\\Py", "python.exe"), "app.py")
        self.assertIn("pythonw.exe", cmd)
        self.assertTrue(cmd.endswith('"app.py"'))

    def test_autostart_on_and_off(self):
        reg = FakeReg()
        reg.store.clear()
        self.assertFalse(p.is_autostart(reg))
        self.assertTrue(p.set_autostart(True, "cmd", reg))
        self.assertTrue(p.is_autostart(reg))
        self.assertTrue(p.set_autostart(False, "cmd", reg))
        self.assertFalse(p.is_autostart(reg))
        self.assertTrue(p.set_autostart(False, "cmd", reg))  # already off is fine

    def test_import_rejects_foreign_files(self):
        with tempfile.TemporaryDirectory() as d:
            good, bad, broken = (os.path.join(d, n) for n in ("g.json", "b.json", "x.json"))
            json.dump({"language": "da"}, open(good, "w"))
            json.dump({"hello": 1}, open(bad, "w"))
            open(broken, "w").write("{nope")
            self.assertEqual(p.read_settings_file(good)["language"], "da")
            with self.assertRaises(ValueError):
                p.read_settings_file(bad)
            with self.assertRaises(ValueError):
                p.read_settings_file(broken)  # JSONDecodeError is a ValueError

    def test_reset_keeps_a_copy(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "s.json")
            open(f, "w").write('{"language": "en"}')
            p.reset_file(f)
            self.assertEqual(open(f).read(), "{}")
            self.assertTrue(os.path.exists(f + ".before_reset"))
            self.assertFalse(os.path.exists(f + ".bak"))  # .bak is a load fallback and would undo the reset



class ToolOrder(unittest.TestCase):
    def test_merge(self):
        self.assertEqual(p.merge_tool_order(None), list(p.TOOL_KEYS))
        self.assertEqual(p.merge_tool_order(["note", "read", "read", "x"]), ["note", "read", "speak", "words", "menu"])

    def test_move(self):
        order = list(p.TOOL_KEYS)
        self.assertEqual(p.move_tool(order, "read", 1)[:2], ["speak", "read"])
        self.assertEqual(p.move_tool(order, "read", -1), order)
        self.assertEqual(p.move_tool(order, "menu", 1), order)
        self.assertEqual(p.move_tool(order, "menu", -1)[-2:], ["menu", "note"])
        self.assertEqual(p.move_tool(order, "zzz", 1), order)


if __name__ == "__main__":
    unittest.main()


class StartMenu(unittest.TestCase):
    def test_spec_and_shortcut(self):
        import tempfile
        from dyslexia_app.core import preferences as p
        self.assertEqual(p.shortcut_spec(True, r"C:\x\WordBlind.exe", "s.py")[:2], (r"C:\x\WordBlind.exe", ""))
        folder = tempfile.mkdtemp()
        calls = []

        def run(cmd, env, timeout, creationflags):
            calls.append(env)
            open(env["WB_LNK"], "w").write("lnk")
        self.assertFalse(p.has_start_menu_shortcut(folder))
        self.assertTrue(p.set_start_menu_shortcut(True, "t.exe", "", "w", "i.ico", folder=folder, run=run))
        self.assertTrue(p.has_start_menu_shortcut(folder))
        self.assertTrue(calls[0]["WB_LNK"].endswith("Word Blind.lnk"))
        self.assertTrue(p.set_start_menu_shortcut(False, "t.exe", "", "w", "i.ico", folder=folder))
        self.assertFalse(p.has_start_menu_shortcut(folder))

    def test_failure_is_false(self):
        import tempfile
        from dyslexia_app.core import preferences as p

        def boom(*a, **k):
            raise OSError("no powershell")
        self.assertFalse(p.set_start_menu_shortcut(True, "t", "", "w", "i", folder=tempfile.mkdtemp(), run=boom))


class TabOrderTests(unittest.TestCase):
    def test_merge_and_move_tabs(self):
        from dyslexia_app.core import preferences as p
        self.assertEqual(p.merge_tab_order(None), list(p.TAB_KEYS))
        self.assertEqual(p.merge_tab_order(["dict", "dict", "x", "note"]), ["dict", "note", "todo", "grammar"])
        self.assertEqual(p.move_tab(list(p.TAB_KEYS), "dict", -1), ["note", "todo", "dict", "grammar"])
        self.assertEqual(p.move_tab(list(p.TAB_KEYS), "note", -1), list(p.TAB_KEYS))
        self.assertEqual(p.move_tab(list(p.TAB_KEYS), "dict", 1), list(p.TAB_KEYS))
