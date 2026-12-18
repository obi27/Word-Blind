# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Reading and writing the settings file safely.

Writing goes through a temporary file, so a crash or a full disk never leaves half a file behind,
and the previous version is kept as a '.bak' copy."""
import json
import os


def write_json_atomic(path, payload):
    """Writes the settings. Raises OSError (or ValueError/TypeError) when it cannot be done."""
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    if os.path.exists(path):
        os.replace(path, path + ".bak")
    os.replace(tmp_path, path)


def as_float(value, default, low, high):
    """A saved number, kept inside its limits; a damaged value becomes the default instead of an error."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if number != number:  # NaN
        return default
    return max(low, min(high, number))


def as_int(value, default, low, high):
    return int(as_float(value, default, low, high))
