# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Reads the text out of a PDF file, one page at a time (uses the optional 'pypdf' package, BSD licence).

A PDF made from a scan has no text inside it. Such a file is reported as having no text, and the screen
snip (picture reading) of the main program is the way to read it."""
import os
import re

from ..core.logsetup import get_logger

LOG = get_logger("pdf")


class PdfError(Exception):
    """Carries a short reason key: 'missing_package', 'locked', 'unreadable', 'no_text'."""

    def __init__(self, key, detail=""):
        super().__init__(key + (": " + detail if detail else ""))
        self.key = key


def available():
    try:
        import pypdf  # noqa: F401
        return True
    except Exception:
        return False


_BULLET = re.compile(r"^\s*([•·▪●◦\-–*]|\d{1,3}[.)])\s+")


def clean_page_text(raw):
    """Turns the text of a PDF page into text that reads well aloud: joins lines that belong to the same
    sentence, repairs words split with a hyphen at the end of a line, and keeps headings and list items apart."""
    if not raw:
        return ""
    text = raw.replace("\r\n", "\n").replace("\r", "\n").replace("­", "").replace(" ", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"([^\W\d_])-\n([a-zæøå])", r"\1\2", text)  # exam-\nple -> example
    lines = [ln.strip() for ln in text.split("\n")]
    out, current = [], ""
    for ln in lines:
        if not ln:
            if current:
                out.append(current)
                current = ""
            continue
        if not current:
            current = ln
            continue
        ends_sentence = current[-1] in ".!?:;…"
        looks_like_heading = len(current) < 40 and not current.endswith(",") and ln[:1].isupper()
        if (ends_sentence and ln[:1].isupper()) or looks_like_heading or _BULLET.match(ln) or ln[:1].isdigit() and ends_sentence:
            out.append(current)
            current = ln
        else:
            current += " " + ln
    if current:
        out.append(current)
    return "\n".join(out).strip()


class PdfDocument:
    def __init__(self, path):
        self.path = path
        self.name = os.path.basename(path)
        self._pages = []
        self._cache = {}
        try:
            import pypdf
        except Exception as err:
            raise PdfError("missing_package", str(err))
        try:
            self._reader = pypdf.PdfReader(path)
            if getattr(self._reader, "is_encrypted", False):
                try:
                    ok = self._reader.decrypt("")
                except Exception:
                    ok = 0
                if not ok:
                    raise PdfError("locked")
            self.page_count = len(self._reader.pages)
        except PdfError:
            raise
        except Exception as err:
            LOG.warning("Could not open %s: %s", path, err)
            raise PdfError("unreadable", str(err))
        if self.page_count == 0:
            raise PdfError("unreadable", "no pages")

    def page_text(self, index):
        """The cleaned text of page 'index' (0 based). Empty string if the page has no text."""
        if index not in self._cache:
            try:
                raw = self._reader.pages[index].extract_text() or ""
            except Exception as err:
                LOG.warning("Page %s of %s could not be read: %s", index + 1, self.name, err)
                raw = ""
            self._cache[index] = clean_page_text(raw)
        return self._cache[index]

    def first_page_with_text(self, start=0, limit=15):
        for i in range(start, min(self.page_count, start + limit)):
            if self.page_text(i).strip():
                return i
        return None
