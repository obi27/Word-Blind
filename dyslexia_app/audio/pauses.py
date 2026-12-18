# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Natural pauses at punctuation while reading aloud.

The reader makes the audio for one sentence at a time. Here silence is added after commas, colons and
sentence ends, and the word timings are shifted to match, so the green word marker stays in step."""
import numpy as np

# milliseconds at "Normal": after a comma, after : ; or a dash, after . ! ? …
BASE_MS = (140, 240, 380)
LEVELS = {"off": 0.0, "short": 0.6, "normal": 1.0, "long": 1.7}


def pause_after(word, is_abbreviation=None):
    """Which pause follows this word: 0 none, 1 comma, 2 colon or semicolon, 3 sentence end."""
    core = (word or "").rstrip("\"'”’)]»")
    if not core:
        return 0
    last = core[-1]
    if last in ".!?…":
        if last == "." and is_abbreviation is not None and is_abbreviation(core):
            return 0
        return 3
    if last in ":;":
        return 2
    if last in ",–—":
        return 1
    return 0


def add_pauses(audio, words, scale=1.0, is_abbreviation=None):
    """audio = (samples, sample_rate, word_start_times). Returns the same triple with silence added."""
    data, rate, times = audio
    if scale <= 0 or not words or len(times) != len(words):
        return audio
    inserts = []  # (sample index, number of silent samples)
    for i, w in enumerate(words):
        kind = pause_after(w, is_abbreviation)
        if not kind:
            continue
        at = int(times[i + 1] * rate) if i + 1 < len(words) else len(data)
        inserts.append((min(max(at, 0), len(data)), int(BASE_MS[kind - 1] * scale * rate / 1000.0), i))
    if not inserts:
        return audio
    pieces, new_times, shift, cursor = [], list(times), 0, 0
    for at, silence, i in inserts:
        pieces.append(data[cursor:at])
        pieces.append(np.zeros((silence,) + data.shape[1:], dtype=data.dtype))
        cursor = at
        shift += silence
        for j in range(i + 1, len(new_times)):
            new_times[j] = times[j] + shift / float(rate)
    pieces.append(data[cursor:])
    return np.concatenate(pieces, axis=0), rate, new_times
