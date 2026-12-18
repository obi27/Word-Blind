# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""One lock for every use of the clipboard, and copy/paste that retries when another program holds it."""
import threading
import time

import pyperclip

from ..core.logsetup import get_logger

LOG = get_logger("clipboard")

# Held for the whole "save clipboard, use it, restore it" sequence, so two actions never overlap.
CLIP_LOCK = threading.RLock()


def safe_copy(text, tries=6, wait=0.03):
    for attempt in range(tries):
        try:
            pyperclip.copy(text)
            return True
        except Exception as err:
            LOG.info("copy attempt %s failed: %s", attempt + 1, err)
            time.sleep(wait * (attempt + 1))
    return False


def safe_paste(tries=6, wait=0.03):
    """Returns the clipboard text, or None if it stayed locked."""
    for attempt in range(tries):
        try:
            return pyperclip.paste()
        except Exception as err:
            LOG.info("paste attempt %s failed: %s", attempt + 1, err)
            time.sleep(wait * (attempt + 1))
    return None
