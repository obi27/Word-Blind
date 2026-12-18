# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Run with:  python -m unittest discover tests"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dyslexia_app.core.settings_store import write_json_atomic, as_float, as_int  # noqa: E402


class SettingsStoreTest(unittest.TestCase):
    def test_save_writes_the_file_and_keeps_the_previous_one_as_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "data.json")
            write_json_atomic(path, {"language": "da", "note_content": "æøå"})
            write_json_atomic(path, {"language": "en"})
            with open(path, encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"language": "en"})
            with open(path + ".bak", encoding="utf-8") as f:
                self.assertEqual(json.load(f)["note_content"], "æøå")
            self.assertFalse(os.path.exists(path + ".tmp"))

    def test_a_failed_save_raises_and_leaves_the_old_file_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "data.json")
            write_json_atomic(path, {"language": "da"})
            with self.assertRaises(TypeError):
                write_json_atomic(path, {"bad": object()})
            with open(path, encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"language": "da"})

    def test_damaged_numbers_fall_back_instead_of_stopping_the_load(self):
        self.assertEqual(as_float("fast", 1.0, 0.5, 2.0), 1.0)
        self.assertEqual(as_float(None, 1.0, 0.5, 2.0), 1.0)
        self.assertEqual(as_float(9, 1.0, 0.5, 2.0), 2.0)
        self.assertEqual(as_int("x", 14, 11, 24), 14)
        self.assertEqual(as_int(3, 14, 11, 24), 11)


if __name__ == "__main__":
    unittest.main()
