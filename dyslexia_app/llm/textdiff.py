# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Splits the difference between two texts into separate changes that can each be undone.

Words mode is used for grammar fixes, sentence mode for rewrites. The pieces keep their spaces, so putting
all the pieces back together gives exactly the original text, and accepting every change gives exactly the
new text."""
import difflib
import re

_WORDS = re.compile(r"\s+|\S+")
_SENTENCES = re.compile(r"[^.!?\n]+[.!?]*[ \t]*|\n+|[.!?]+[ \t]*")


def split_words(text):
    return _WORDS.findall(text or "")


def split_sentences(text):
    return [s for s in _SENTENCES.findall(text or "") if s]


def diff_hunks(old_units, new_units):
    """A list of changes: {"start", "end", "old", "new"}. start/end index old_units."""
    matcher = difflib.SequenceMatcher(None, old_units, new_units, autojunk=False)
    raw = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag != "equal":
            raw.append([i1, i2, j1, j2])
    merged = []
    for h in raw:
        if merged:
            prev = merged[-1]
            gap = old_units[prev[1]:h[0]]
            # two changes with only spaces between them are one change to the person reading
            if gap and all(not g.strip() for g in gap) and len(gap) == 1:
                prev[1], prev[3] = h[1], h[3]
                continue
        merged.append(h)
    hunks = []
    for i1, i2, j1, j2 in merged:
        hunks.append({"start": i1, "end": i2, "old": "".join(old_units[i1:i2]), "new": "".join(new_units[j1:j2])})
    return hunks


def apply_hunks(old_units, hunks, rejected=()):
    """The text with every change applied except the rejected ones (by index in hunks)."""
    out = []
    pos = 0
    for idx, h in enumerate(hunks):
        out.append("".join(old_units[pos:h["start"]]))
        out.append(h["old"] if idx in rejected else h["new"])
        pos = h["end"]
    out.append("".join(old_units[pos:]))
    return "".join(out)


def describe(hunk, limit=40):
    """A short line for the list of changes: 'old → new', '+ new' or '− old'."""
    def short(s):
        s = " ".join(s.split())
        return s if len(s) <= limit else s[:limit - 1] + "…"
    old, new = short(hunk["old"]), short(hunk["new"])
    if old and new:
        return f"{old}  →  {new}"
    return f"+ {new}" if new else f"− {old}"


def classify(hunk):
    """What kind of change this is: capital, punctuation, spelling, added, removed or word."""
    old, new = hunk["old"].strip(), hunk["new"].strip()
    if old and not new:
        return "removed"
    if new and not old:
        return "added"
    if old.lower() == new.lower():
        return "capital"
    strip = lambda s: re.sub(r"[\W_]", "", s.lower())  # noqa: E731
    if strip(old) == strip(new):
        return "punctuation"
    if len(old.split()) == len(new.split()) == 1 or abs(len(old) - len(new)) <= 3:
        if difflib.SequenceMatcher(None, old.lower(), new.lower()).ratio() >= 0.6:
            return "spelling"
    return "word"


def summarize(hunks, rejected=()):
    """{kind: count} for the changes that are still applied, in a fixed order."""
    counts = {}
    for idx, h in enumerate(hunks):
        if idx not in rejected:
            kind = classify(h)
            counts[kind] = counts.get(kind, 0) + 1
    order = ("spelling", "capital", "punctuation", "word", "added", "removed")
    return {k: counts[k] for k in order if k in counts}
