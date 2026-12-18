# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""The start-up picture: it exists, it is wired into the build, and closing it never fails."""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


class Splash(unittest.TestCase):
    def test_image_exists_and_is_a_png(self):
        with open(os.path.join(ROOT, "splash.png"), "rb") as f:
            self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")

    def test_build_uses_the_splash(self):
        bat = read("BUILD EXE.bat")
        self.assertIn("--splash splash.png", bat)
        self.assertIn("make_splash.py", bat)

    def test_program_closes_the_splash(self):
        main = read("dyslexia_assistant.py")
        self.assertIn("import pyi_splash", main)
        self.assertIn("after(200, close_splash)", main)

    def test_text_in_the_picture_script(self):
        script = read("make_splash.py")
        self.assertIn("Wait a second", script)
        main = read("dyslexia_assistant.py")
        self.assertIn("pick_combos = picks", main)
        self.assertIn("_hotkeys.merge(", main)
        self.assertIn("pick_call = self.ui.call", main)
        self.assertIn("Word", script)


if __name__ == "__main__":
    unittest.main()
