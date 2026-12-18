# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""The floating suggestion strip must dock outside the active text box."""
import os
import unittest

from dyslexia_app.ui.geometry import dock_position

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = open(os.path.join(ROOT, "dyslexia_assistant.py"), encoding="utf-8").read()
AREA = (0, 0, 1920, 1080)


class MiniAvoidsText(unittest.TestCase):
    def test_one_line_input_uses_a_stable_left_edge_anchor_below_the_box(self):
        field = (300, 400, 900, 430)
        width, height = 220, 32
        first = dock_position(field, field[0] + 8, width, height, AREA)
        later = dock_position(field, field[0] + 8, width, height, AREA)
        self.assertEqual(first, later)
        self.assertGreaterEqual(first[1], field[3])
        self.assertTrue(first[0] + width <= field[2])

    def test_tall_text_box_docks_outside_its_bounds(self):
        field = (300, 200, 900, 700)
        x, y = dock_position(field, field[0] + 8, 220, 32, AREA)
        self.assertGreaterEqual(y, field[3])
        self.assertTrue(x + 220 <= field[2])

    def test_side_mode_docks_beside_the_text_box(self):
        start = SRC.index("    def _place_mini(self, fast_field=False):")
        end = SRC.index("    def _move_mini(self, width, height, px, py):", start)
        body = SRC[start:end]
        self.assertIn("if field:", body)
        self.assertIn("box = grow_box(field, caret)", body)
        self.assertIn('if mode == "side":', body)
        self.assertIn("dock_side(box, caret, width, height, area, trusted=bool(self._caret_real))", body)
        self.assertIn("dock_position(box, box[0] + 8, width, height, area, above=above)", body)
        self.assertNotIn("if field and not at_tail:", body)

    def test_side_docking_uses_the_space_beside_a_multiline_box(self):
        from dyslexia_app.ui.geometry import dock_side
        x, y = dock_side((300, 200, 900, 700), (600, 400, 424), 220, 32, AREA)
        self.assertEqual(x, 906)
        self.assertGreaterEqual(y, 200)

    def test_a_guessed_cursor_never_puts_the_strip_on_a_one_line_box(self):
        from dyslexia_app.ui.geometry import dock_side
        field = (100, 40, 900, 70)
        x, y = dock_side(field, (300, 45, 65), 222, 30, AREA, trusted=False)
        self.assertGreaterEqual(x, field[2])  # beside the box, not over its text
        x, y = dock_side((1500, 40, 1900, 70), (1600, 45, 65), 222, 30, AREA, trusted=False)
        self.assertTrue(x + 222 <= 1500 or y + 30 <= 40)  # no room on the right: left of it or above it


if __name__ == "__main__":
    unittest.main()
