# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Dictation in one language with single words from the other (Danish with English words, or the reverse).

Whisper is told the main language, so the sentence stays in that language. Words it then spells in a way that
is a real word in neither language are usually words from the other language written by ear ('mieting').
Only those short pieces of sound are listened to again in the other language, and the new spelling is used
when it is a real word there and sounds like what was first written."""
import difflib
import re

PROMPTS = {
    "da": ("Dette er dansk tale med enkelte engelske ord, med æ, ø og å. Vi holder et meeting om vores "
           "workflow, og jeg sender en update på email inden vores deadline."),
    "en": "This is English speech with a few Danish words. We had smørrebrød for lunch, and it was very hyggelig.",
}
MAX_GROUPS = 6     # at most this many pieces are listened to again, so dictation stays fast
MIN_SIMILAR = 0.5  # how alike the first and the second spelling must be

_TOKEN = re.compile(r"^(\W*)(.*?)(\W*)$", re.S)
_FOLD = str.maketrans({"æ": "e", "ø": "o", "å": "o", "é": "e"})


def split_token(text):
    """' meeting,' -> (' ', 'meeting', ',')"""
    lead, core, trail = _TOKEN.match(text or "").groups()
    return lead, core, trail


def similar(a, b):
    a, b = a.lower().translate(_FOLD), b.lower().translate(_FOLD)
    return difflib.SequenceMatcher(None, a, b).ratio()


def is_suspect(core, first, known_main, known_other):
    """A word that is a real word in neither language. Names (capital letter inside a sentence) are left alone."""
    if len(core) < 3 or not core.replace("'", "").replace("-", "").isalpha():
        return False
    if core[0].isupper() and not first:
        return False
    return not known_main(core) and not known_other(core)


def find_groups(words, known_main, known_other):
    """Lists of word positions that should be heard again; neighbours are kept together ('machine learning')."""
    groups, run = [], []
    for i, (text, _start, _end, _prob) in enumerate(words):
        if is_suspect(split_token(text)[1], i == 0, known_main, known_other):
            run.append(i)
        elif run:
            groups.append(run)
            run = []
    if run:
        groups.append(run)
    return groups[:MAX_GROUPS]


def accept(original, candidate, known_other):
    """True when the second spelling is made of real words in the other language and resembles the first."""
    old = [split_token(t)[1] for t in original.split()]
    new = [split_token(t)[1] for t in candidate.split()]
    new = [w for w in new if w]
    if not new or len(new) > len(old) + 1:
        return False
    if not all(known_other(w) for w in new):
        return False
    return similar("".join(old), "".join(new)) >= MIN_SIMILAR


def mix_languages(words, hear_again, known_main, known_other):
    """words: [(text, start, end, probability)] from Whisper in the main language.
    hear_again(start, end) returns that piece of sound written in the other language. Returns the final text."""
    texts = [w[0] for w in words]
    for group in find_groups(words, known_main, known_other):
        first, last = group[0], group[-1]
        original = " ".join(split_token(texts[i])[1] for i in group)
        try:
            candidate = (hear_again(words[first][1], words[last][2]) or "").strip()
        except Exception:
            continue
        if not accept(original, candidate, known_other):
            continue
        new = " ".join(w for w in (split_token(t)[1] for t in candidate.split()) if w)
        if not split_token(texts[first])[1][:1].isupper():
            new = new[:1].lower() + new[1:]
        elif first == 0:
            new = new[:1].upper() + new[1:]
        texts[first] = split_token(texts[first])[0] + new + split_token(texts[last])[2]
        for i in group[1:]:
            texts[i] = ""
    return re.sub(r"\s+", " ", "".join(texts)).strip()
