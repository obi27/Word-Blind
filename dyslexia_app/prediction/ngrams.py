# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Remembers which words follow which, so likely phrases rise to the top of the suggestions.

Two sources work together: the short built-in 'next word' lists of the predictor, and this model, which learns
from what the user types and chooses. It stores only words that are real dictionary words (a misspelling is
never learned), nothing from password boxes, and everything stays in one small file on this computer."""
import json
import os
import re
import threading
import time

from ..core.logsetup import get_logger

LOG = get_logger("ngrams")
_WORD = re.compile(r"^[^\W\d_][\w'’-]*$", re.UNICODE)


class NgramModel:
    MAX_PER_KEY = 40
    MAX_KEYS = 6000

    def __init__(self, path=None, enabled=True):
        self.path = path
        self.enabled = enabled
        self.bi = {}   # "lang|previous" -> {word: count}
        self.tri = {}  # "lang|before previous previous" -> {word: count}
        self._dirty = 0
        self._lock = threading.RLock()
        self._saving = False
        self.load()

    @staticmethod
    def _clean(word):
        word = (word or "").strip().lower().strip(".,;:!?\"()[]{}")
        return word if word and _WORD.match(word) and len(word) <= 30 else ""

    # ---- learning ---------------------------------------------------
    def learn(self, lang, prev2, prev1, word):
        if not self.enabled:
            return
        word, prev1, prev2 = self._clean(word), self._clean(prev1), self._clean(prev2)
        if len(word) < 2 or not prev1:
            return
        with self._lock:
            self._bump(self.bi, f"{lang}|{prev1}", word)
            if prev2:
                self._bump(self.tri, f"{lang}|{prev2} {prev1}", word)
            self._dirty += 1
            if self._dirty >= 30:
                self.save_async()

    def _bump(self, table, key, word):
        slot = table.setdefault(key, {})
        slot[word] = slot.get(word, 0) + 1
        if len(slot) > self.MAX_PER_KEY:
            for w, _ in sorted(slot.items(), key=lambda kv: kv[1])[:len(slot) - self.MAX_PER_KEY]:
                del slot[w]
        if len(table) > self.MAX_KEYS:
            for k in sorted(table, key=lambda k: sum(table[k].values()))[:len(table) - self.MAX_KEYS]:
                del table[k]

    # ---- asking -----------------------------------------------------
    def scores(self, lang, prev2, prev1):
        """{word: score}. A word that followed the last TWO words counts more than one that followed the last."""
        prev1, prev2 = self._clean(prev1), self._clean(prev2)
        found = {}
        if not (self.enabled and prev1):
            return found
        with self._lock:
            for word, n in self.bi.get(f"{lang}|{prev1}", {}).items():
                found[word] = found.get(word, 0) + n
            if prev2:
                for word, n in self.tri.get(f"{lang}|{prev2} {prev1}", {}).items():
                    found[word] = found.get(word, 0) + 4 * n
        return found

    def continuations(self, lang, prev2, prev1, prefix="", limit=8, accept=None):
        """Learned next words that begin with 'prefix' (or fit accept(word)), best first."""
        prefix = (prefix or "").lower()
        ranked = sorted(self.scores(lang, prev2, prev1).items(), key=lambda kv: (-kv[1], kv[0]))
        out = []
        for word, _ in ranked:
            if accept is not None:
                if not accept(word):
                    continue
            elif prefix and not word.startswith(prefix):
                continue
            out.append(word)
            if len(out) >= limit:
                break
        return out

    # ---- saving -----------------------------------------------------
    def load(self):
        if not self.path or not os.path.exists(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.bi = {k: {w: int(n) for w, n in v.items()} for k, v in data.get("bi", {}).items()}
            self.tri = {k: {w: int(n) for w, n in v.items()} for k, v in data.get("tri", {}).items()}
        except Exception as err:
            LOG.warning("Could not read the phrase history: %s", err)
            self.bi, self.tri = {}, {}

    def save(self):
        if not self.path:
            return
        with self._lock:
            payload = json.dumps({"version": 1, "saved": int(time.time()), "bi": self.bi, "tri": self.tri},
                                 ensure_ascii=False)
            self._dirty = 0
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(payload)
            os.replace(tmp, self.path)
        except Exception as err:
            LOG.warning("Could not save the phrase history: %s", err)

    def save_async(self):
        if self._saving:
            return
        self._saving = True

        def work():
            try:
                self.save()
            finally:
                self._saving = False
        threading.Thread(target=work, daemon=True, name="ngram-save").start()

    def forget(self):
        with self._lock:
            self.bi, self.tri, self._dirty = {}, {}, 0
        try:
            if self.path and os.path.exists(self.path):
                os.remove(self.path)
        except Exception as err:
            LOG.warning("Could not delete the phrase history: %s", err)
