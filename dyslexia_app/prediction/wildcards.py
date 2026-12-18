# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Wildcard word search for people who know the shape of a word but not every letter.

    *   any run of letters (also none)       ha*ing   ->  having, hashing, harvesting
    ?   exactly one unknown letter           ha?ing   ->  having, hating
    #   exactly one unknown letter (same)    ha#ing   ->  having, hating

A pattern describes the WHOLE word, so 'hou*e' finds house, but not housing."""
import re

WILDCARDS = "*?#"
_LETTER = r"[^\W\d_]"


def has_wildcard(text):
    return any(c in WILDCARDS for c in (text or ""))


def literal_count(pattern):
    return sum(1 for c in pattern if c not in WILDCARDS)


def to_regex(pattern):
    parts = []
    for c in pattern.lower():
        if c == "*":
            parts.append(_LETTER + "*")
        elif c in "?#":
            parts.append(_LETTER)
        else:
            parts.append(re.escape(c))
    return re.compile("".join(parts))


class WordIndex:
    """A word list grouped by first letter and by length, so a search only looks at a small part of it."""

    def __init__(self, words):
        self.by_first, self.by_len = {}, {}
        for w in words:
            if not w:
                continue
            self.by_first.setdefault(w[0], []).append(w)
            self.by_len.setdefault(len(w), []).append(w)
        self.all = words

    def bucket(self, pattern):
        p = pattern.lower()
        fixed = "*" not in p
        if p[0] not in WILDCARDS:
            return self.by_first.get(p[0], ())
        if fixed:
            return self.by_len.get(len(p), ())
        return self.all


_cache = {}


def _index_for(words):
    key = (id(words), len(words))
    index = _cache.get(key)
    if index is None:
        if len(_cache) > 12:
            _cache.clear()
        index = _cache[key] = WordIndex(words)
    return index


def find(pattern, sources, limit=30, skip=()):
    """Words that fit 'pattern'. 'sources' are word lists, most useful first (e.g. most common first).
    Returns lowercase words in source order, without duplicates."""
    pattern = (pattern or "").strip().lower()
    if not pattern or literal_count(pattern) < 1:
        return []
    rx = to_regex(pattern)
    fixed_len = None if "*" in pattern else len(pattern)
    min_len = literal_count(pattern)
    found, seen = [], set(skip)
    for words in sources:
        if not words:
            continue
        for w in _index_for(words).bucket(pattern):
            if len(w) < min_len or (fixed_len is not None and len(w) != fixed_len):
                continue
            if w in seen:
                continue
            lw = w.lower()
            if rx.fullmatch(lw):
                seen.add(w)
                found.append(lw)
                if len(found) >= limit:
                    return found
    return found


def matches(pattern, word):
    return bool(to_regex(pattern).fullmatch((word or "").lower()))
