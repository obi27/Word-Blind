# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dyslexia_app.llm import engine, textdiff  # noqa: E402


class FakeCtx:
    def __init__(self, llm):
        self.llm = llm

    def kv_cache_seq_rm(self, seq, p0, p1):
        return True

    def get_logits(self):
        return self.llm.logits


class FakeLlama:
    """Words are token numbers: a dictionary of word -> id. The logits are set per test."""
    def __init__(self, reply="", vocab=None):
        self.vocab = vocab or {}
        self.reply = reply
        self.n_tokens = 0
        self.evaluated = []
        self.logits = [0.0] * 50
        self._ctx = FakeCtx(self)
        self.prompts = []

    def tokenize(self, data, add_bos=True, special=False):
        ids = [1] if add_bos else []
        for w in data.decode().split():
            ids.append(self.vocab.setdefault(w, len(self.vocab) + 2))
        return ids

    def n_vocab(self):
        return 50

    def reset(self):
        self.n_tokens = 0
        self.evaluated = []

    def eval(self, tokens):
        self.evaluated.append(list(tokens))
        self.n_tokens += len(tokens)

    def create_chat_completion(self, messages, max_tokens, temperature, top_p):
        self.prompts.append(messages[0]["content"])
        return {"choices": [{"message": {"content": self.reply}}]}


def make(reply="", vocab=None):
    fake = FakeLlama(reply, vocab)
    llm = engine.LocalLLM([tempfile.mkdtemp()], loader=lambda path, threads: fake, ram=lambda: (8.0, 4.0))
    return llm, fake


def with_model(llm):
    d = llm.folders[0]
    open(os.path.join(d, "gemma-4-E2B-it-Q4_K_M.gguf"), "wb").write(b"x")
    return llm


class Diff(unittest.TestCase):
    def test_round_trip(self):
        a = textdiff.split_words("I has a dog and he is big")
        b = textdiff.split_words("I have a dog and he is big")
        hunks = textdiff.diff_hunks(a, b)
        self.assertEqual(textdiff.apply_hunks(a, hunks), "I have a dog and he is big")
        self.assertEqual(textdiff.apply_hunks(a, hunks, rejected={0}), "I has a dog and he is big")

    def test_each_change_separately(self):
        a = textdiff.split_words("teh cat sat on teh mat")
        b = textdiff.split_words("the cat sat on the mat")
        hunks = textdiff.diff_hunks(a, b)
        self.assertEqual(len(hunks), 2)
        self.assertEqual(textdiff.apply_hunks(a, hunks, {0}), "teh cat sat on the mat")
        self.assertEqual(textdiff.apply_hunks(a, hunks, {1}), "the cat sat on teh mat")
        self.assertEqual(textdiff.apply_hunks(a, hunks, {0, 1}), "teh cat sat on teh mat")

    def test_neighbouring_words_are_one_change(self):
        a = textdiff.split_words("jeg har en hund")
        b = textdiff.split_words("jeg havde et dyr")
        self.assertEqual(len(textdiff.diff_hunks(a, b)), 1)

    def test_insert_and_delete(self):
        a = textdiff.split_words("a b c")
        self.assertEqual(textdiff.describe(textdiff.diff_hunks(a, textdiff.split_words("a b x c"))[0]).strip()[0], "+")
        h = textdiff.diff_hunks(a, textdiff.split_words("a c"))
        self.assertEqual(textdiff.apply_hunks(a, h), "a c")
        self.assertTrue(textdiff.describe(h[0]).startswith("−"))

    def test_sentences(self):
        a = textdiff.split_sentences("Give me the money. Now! Thanks.")
        b = textdiff.split_sentences("Could you please send the money? Now! Thanks.")
        self.assertEqual("".join(a), "Give me the money. Now! Thanks.")
        h = textdiff.diff_hunks(a, b)
        self.assertEqual(len(h), 1)
        self.assertEqual(textdiff.apply_hunks(a, h, {0}), "Give me the money. Now! Thanks.")


class Checks(unittest.TestCase):
    def test_language(self):
        self.assertTrue(engine.looks_like("Jeg har en hund og den er stor", "da"))
        self.assertFalse(engine.looks_like("I have a dog and it is the best", "da"))
        self.assertFalse(engine.looks_like("Jeg har en hund og den er stor", "en"))
        self.assertTrue(engine.looks_like("Hej", "en"))  # too short to tell

    def test_clean_output(self):
        self.assertEqual(engine.clean_output("<think>hmm</think>\nHello"), "Hello")
        self.assertEqual(engine.clean_output("<text>Hello there</text>"), "Hello there")
        self.assertEqual(engine.clean_output("```\nHi\n```"), "Hi")
        self.assertEqual(engine.clean_output("Hi<end_of_turn>"), "Hi")

    def test_fix_must_stay_close(self):
        orig = "I has a dog and he is the best friend that I have"
        self.assertTrue(engine.accept_fix(orig, "I have a dog and he is the best friend that I have", "en"))
        self.assertFalse(engine.accept_fix(orig, "Dogs are mammals of the family Canidae that live with people", "en"))
        self.assertFalse(engine.accept_fix(orig, "", "en"))

    def test_blend_keeps_same_words(self):
        order = engine.blend_order(["a", "b", "c"], [0.0, 5.0, None])
        self.assertEqual(sorted(order), ["a", "b", "c"])
        self.assertEqual(order[0], "b")
        self.assertEqual(order[-1], "c")

    def test_blend_original_order_pulls(self):
        # nearly equal scores: the word list's own order wins
        self.assertEqual(engine.blend_order(["a", "b"], [1.0, 1.2])[0], "a")


class Model(unittest.TestCase):
    def test_find_model_prefers_e2b(self):
        d = tempfile.mkdtemp()
        for n in ("gemma-4-E4B-it-Q4_K_M.gguf", "gemma-4-E2B-it-Q4_K_M.gguf", "other.gguf", "mmproj-x.gguf"):
            open(os.path.join(d, n), "wb").write(b"x")
        self.assertTrue(engine.find_model([d]).endswith("E2B-it-Q4_K_M.gguf"))
        self.assertIsNone(engine.find_model([tempfile.mkdtemp()]))

    def test_status(self):
        llm, _ = make()
        self.assertEqual(llm.status(), "no_model")
        with_model(llm)
        self.assertEqual(llm.status(), "idle")
        llm._ram = lambda: (0.000000000001, 0.0)
        self.assertEqual(llm.status(), "too_big")

    def test_unload_when_idle(self):
        llm, fake = make("x")
        with_model(llm)
        llm._ensure_loaded()
        llm.last_used = 1.0
        llm.unload_if_idle(1)
        self.assertEqual(llm.status(), "idle")


class Rerank(unittest.TestCase):
    def setUp(self):
        self.vocab = {"i": 2, "went": 3, "to": 4, "the": 5, "hospital": 6, "house": 7, "horse": 8}
        self.llm, self.fake = make(vocab=self.vocab)
        with_model(self.llm)

    def test_model_score_reorders(self):
        self.fake.logits[6] = 9.0  # hospital
        self.fake.logits[7] = 1.0
        self.fake.logits[8] = 0.0
        out = self.llm.rerank(["i", "went", "to", "the"], ["house", "horse", "hospital"], "en")
        self.assertEqual(out[0], "hospital")
        self.assertEqual(sorted(out), ["horse", "hospital", "house"])

    def test_never_adds_words(self):
        out = self.llm.rerank(["i", "went"], ["house", "horse"], "en")
        self.assertEqual(sorted(out), ["horse", "house"])

    def test_start_is_reused(self):
        self.llm.rerank(["i", "went", "to"], ["house", "horse"], "en")
        first = self.fake.evaluated[-1]
        self.llm.rerank(["i", "went", "to", "the"], ["house", "horse"], "en")
        self.assertLess(len(self.fake.evaluated[-1]), len(first) + 1)
        self.assertEqual(len(self.fake.evaluated[-1]), 1)

    def test_no_context_or_one_word_unchanged(self):
        self.assertEqual(self.llm.rerank([], ["b", "a"], "en"), ["b", "a"])
        self.assertEqual(self.llm.rerank(["i"], ["b"], "en"), ["b"])

    def test_failure_keeps_order(self):
        def boom(*a, **k):
            raise RuntimeError("no")
        self.fake.eval = boom
        self.assertEqual(self.llm.rerank(["i", "went"], ["b", "a"], "en"), ["b", "a"])
        self.assertTrue(self.llm.last_error)

    def test_busy_model_keeps_order(self):
        with self.llm._lock:
            self.assertEqual(self.llm.rerank(["i", "went"], ["b", "a"], "en"), ["b", "a"])


class Text(unittest.TestCase):
    def test_fix_accepts_small_change(self):
        llm, fake = make("I have a dog and he is the best friend that I have.")
        with_model(llm)
        out = llm.fix_grammar("I has a dog and he is the best friend that I have.", "en")
        self.assertEqual(out, "I have a dog and he is the best friend that I have.")
        self.assertIn("English", fake.prompts[0])
        self.assertIn("do not translate", fake.prompts[0].lower())

    def test_fix_rejects_wild_answer(self):
        llm, _ = make("Here is a poem about the sea that is long and wet and has nothing to do with it at all today.")
        with_model(llm)
        text = "I has a dog and he is the best."
        self.assertEqual(llm.fix_grammar(text, "en"), text)

    def test_fix_rejects_wrong_language(self):
        llm, _ = make("I have a dog and it is the best friend that I have")
        with_model(llm)
        text = "Jeg har en hund og den er min bedste ven som jeg har"
        self.assertEqual(llm.fix_grammar(text, "da"), text)

    def test_fix_keeps_line_breaks(self):
        llm, _ = make("Jeg har en hund.")
        with_model(llm)
        self.assertEqual(llm.fix_grammar("Jeg har en hund.\n\n", "da"), "Jeg har en hund.\n\n")

    def test_error_returns_none(self):
        llm, fake = make()
        with_model(llm)
        fake.create_chat_completion = lambda **k: (_ for _ in ()).throw(RuntimeError("x"))
        self.assertIsNone(llm.fix_grammar("Jeg har en hund", "da"))
        self.assertIsNone(llm.rewrite("Jeg har en hund", "da", "friendly"))

    def test_rewrite_modes(self):
        llm, fake = make("Hej, jeg vil gerne bede dig sende pengene i dag, tak.")
        with_model(llm)
        out = llm.rewrite("giv mig pengene i dag", "da", "professional")
        self.assertTrue(out.startswith("Hej"))
        self.assertIn("Danish", fake.prompts[0])
        self.assertIn("professional", fake.prompts[0])
        llm.rewrite("giv mig pengene i dag", "da", "friendly")
        self.assertIn("friendly", fake.prompts[1])
        llm.rewrite("giv mig pengene i dag", "da", "nonsense")  # unknown mode falls back
        self.assertIn("professional", fake.prompts[2])

    def test_rewrite_rejects_other_language(self):
        llm, _ = make("Please send the money today and thank you very much for the help that you give")
        with_model(llm)
        self.assertIsNone(llm.rewrite("Send mig pengene i dag og tak for det som du har gjort", "da", "friendly"))

    def test_chunks_keep_everything(self):
        text = ("Linje et er her. " * 30 + "\n\n") * 4
        self.assertEqual("".join(engine.LocalLLM._chunks(text)), text)


class Summary(unittest.TestCase):
    def test_summarize(self):
        from dyslexia_app.llm import textdiff as t
        old = t.split_words("i went to the skool , and it was fun")
        new = t.split_words("I went to the school, and it was great")
        hunks = t.diff_hunks(old, new)
        kinds = t.summarize(hunks)
        self.assertGreaterEqual(sum(kinds.values()), 3)
        self.assertIn("spelling", kinds)
        self.assertEqual(t.classify({"old": "i", "new": "I"}), "capital")
        self.assertEqual(t.classify({"old": "x ,", "new": "x"}), "punctuation")
        self.assertEqual(t.classify({"old": "", "new": "the"}), "added")
        self.assertEqual(t.summarize(hunks, rejected={0}), t.summarize(hunks[1:]))


class Edge(unittest.TestCase):
    def test_limit_right(self):
        from dyslexia_app.ui.geometry import limit_right
        self.assertEqual(limit_right(1900, 500, 1920), 1444)   # dragged too far: stops at the right edge
        self.assertEqual(limit_right(300, 500, 1920), 300)     # normal positions are not changed
        self.assertEqual(limit_right(-200, 500, 1920), -200)   # the left side is not touched

    def test_failed_load_waits(self):
        calls = []

        def loader(path, threads):
            calls.append(1)
            raise RuntimeError("bad file")
        llm = engine.LocalLLM([tempfile.mkdtemp()], loader=loader, ram=lambda: (8.0, 4.0))
        with_model(llm)
        for _ in range(3):
            self.assertEqual(llm.rerank(["a", "b"], ["x", "y"], "en"), ["x", "y"])
        self.assertEqual(len(calls), 1)
        self.assertEqual(llm.status(), "error")
        self.assertIn("bad file", llm.warm_up())
        self.assertEqual(len(calls), 2)


class Download(unittest.TestCase):
    def test_pick_file(self):
        names = ["README.md", "mmproj-x-f16.gguf", "gemma-4-E2B-it-Q8_0.gguf", "gemma-4-E2B-it-Q4_K_M.gguf"]
        self.assertEqual(engine.pick_file(names), "gemma-4-E2B-it-Q4_K_M.gguf")
        self.assertIsNone(engine.pick_file(["a.gguf"]))

    def test_download_tries_next_source(self):
        d = tempfile.mkdtemp()

        class Api:
            def list_repo_files(self, repo):
                if repo == "bad":
                    raise OSError("down")
                return ["m-Q4_K_M.gguf"]
        got = engine.download_model(d, repos=("bad", "good"), api=Api(),
                                    fetch=lambda repo_id, filename, local_dir: os.path.join(local_dir, filename))
        self.assertTrue(got.endswith("m-Q4_K_M.gguf"))
        with self.assertRaises(RuntimeError):
            engine.download_model(d, repos=("bad",), api=Api(), fetch=None or (lambda **k: ""))


if __name__ == "__main__":
    unittest.main()
