# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""A rotating log file, so a failed hotkey, OCR pass or grammar check leaves a trace.

The log holds technical messages only (what failed and where). It never receives the text you type or read,
but an error message from a library can occasionally quote a little of it."""
import logging
import logging.handlers
import os
import sys
import threading

ROOT_NAME = "dyslexia"
_state = {"path": None}


class _StreamToLog:
    """Sends everything the program prints to the log file as well (and to the console, if there is one)."""

    def __init__(self, emit, original):
        self._emit = emit
        self._original = original
        self._buffer = ""

    def write(self, text):
        try:
            if self._original is not None:
                self._original.write(text)
        except Exception:
            pass
        self._buffer += text if isinstance(text, str) else str(text)
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            if line.strip():
                self._emit(line.rstrip())
        return len(text)

    def flush(self):
        try:
            if self._original is not None:
                self._original.flush()
        except Exception:
            pass

    def isatty(self):
        return False

    def __getattr__(self, name):
        return getattr(self._original, name)


def log_path():
    return _state["path"]


def get_logger(name=""):
    return logging.getLogger(ROOT_NAME + ("." + name if name else ""))


def setup_logging(folder, max_bytes=512 * 1024, backups=3, redirect_streams=True):
    """Starts the log file in 'folder'. Safe to call twice. Returns the log file path (or None)."""
    root = logging.getLogger(ROOT_NAME)
    if _state["path"]:
        return _state["path"]
    try:
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "dyslexia_assistant.log")
        handler = logging.handlers.RotatingFileHandler(path, maxBytes=max_bytes, backupCount=backups,
                                                       encoding="utf-8")
    except Exception:
        return None
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s [%(threadName)s] %(message)s"))
    root.setLevel(logging.DEBUG)
    root.addHandler(handler)
    root.propagate = False
    _state["path"] = path

    def _crash(exc_type, exc, tb):
        root.critical("Uncaught error", exc_info=(exc_type, exc, tb))
        sys.__excepthook__(exc_type, exc, tb)  # and show it on the console as before

    def _thread_crash(args):
        root.critical("Uncaught error in thread %s", getattr(args.thread, "name", "?"),
                      exc_info=(args.exc_type, args.exc_value, args.exc_traceback))

    sys.excepthook = _crash
    try:
        threading.excepthook = _thread_crash
    except Exception:
        pass
    if redirect_streams:
        out, err = get_logger("print"), get_logger("stderr")
        sys.stdout = _StreamToLog(out.info, sys.stdout)
        sys.stderr = _StreamToLog(err.warning, sys.stderr)
    root.info("Log started (Python %s, %s)", sys.version.split()[0], sys.platform)
    return path


def note(where, err=None):
    """For places that used to swallow an error silently: leaves a line in the log, with the traceback."""
    log = get_logger(where)
    if err is None:
        log.warning("problem")
    else:
        log.warning("%s: %s", type(err).__name__, err, exc_info=(type(err), err, err.__traceback__))


_seen = {}


def swallowed():
    """Used inside an 'except' block that carries on regardless. Logs the error the first time it happens at that
    place in the program, and then only every 50th time, so the log stays readable."""
    try:
        frame = sys._getframe(1)
        key = (frame.f_code.co_filename, frame.f_lineno)
        n = _seen[key] = _seen.get(key, 0) + 1
        if n == 1 or n % 50 == 0:
            get_logger("ignored").info(
                "Carried on after an error at %s line %s (%s time%s)", os.path.basename(key[0]), key[1], n,
                "" if n == 1 else "s", exc_info=sys.exc_info())
    except Exception:
        pass
