# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Windows UI Automation: reads the selected text and finds the text cursor without touching the clipboard.

Uses the optional 'uiautomation' package (MIT). Everything here is best effort: when the package is missing,
the program is not on Windows, or an app does not expose its text, the functions return None and the caller
falls back to the older methods. All UI Automation calls run on ONE background thread (COM likes that), and a
call that takes too long is abandoned, so a slow program can never freeze the window."""
import queue
import sys
import threading
import time

from ..core.logsetup import get_logger

LOG = get_logger("uia")

_auto = None
_import_tried = False


def _load():
    global _auto, _import_tried
    if _import_tried:
        return _auto
    _import_tried = True
    if sys.platform != "win32":
        return None
    try:
        import uiautomation  # noqa: F401
        _auto = uiautomation
    except Exception as err:
        LOG.info("uiautomation is not installed (%s). Older methods are used instead.", err)
        _auto = None
    return _auto


def available():
    return _load() is not None


# ---- the single worker thread ------------------------------------------------
_jobs = queue.Queue()
_thread = None
_thread_lock = threading.Lock()
_inflight = [0]


def _worker():
    auto = _load()
    try:
        with auto.UIAutomationInitializerInThread():
            while True:
                fn, box, done = _jobs.get()
                try:
                    box["value"] = fn(auto)
                except Exception as err:
                    box["error"] = err
                finally:
                    _inflight[0] = max(0, _inflight[0] - 1)
                    done.set()
    except Exception:
        LOG.exception("UI Automation worker stopped")


def _run(fn, timeout):
    """Runs fn(auto) on the worker thread. Returns (ok, value). ok is False on timeout or error."""
    global _thread
    if _load() is None:
        return False, None
    with _thread_lock:
        if _thread is None or not _thread.is_alive():
            _thread = threading.Thread(target=_worker, daemon=True, name="uia")
            _thread.start()
        if _inflight[0] >= 2:  # a program is not answering: do not pile up more questions
            return False, None
        _inflight[0] += 1
    box, done = {}, threading.Event()
    _jobs.put((fn, box, done))
    if not done.wait(timeout):
        LOG.info("UI Automation did not answer within %.2fs", timeout)
        return False, None
    if "error" in box:
        LOG.info("UI Automation error: %s: %s", type(box["error"]).__name__, box["error"])
        return False, None
    return True, box.get("value")


# ---- finding a text range ------------------------------------------------------
def _text_pattern(auto, control):
    """The control (or one of its parents) that can describe text, with its TextPattern."""
    node = control
    for _ in range(4):
        if node is None:
            break
        try:
            pattern = node.GetPattern(auto.PatternId.TextPattern)
        except Exception:
            pattern = None
        if pattern:
            return node, pattern
        try:
            node = node.GetParentControl()
        except Exception:
            break
    return None, None


def _is_password(control):
    try:
        return bool(control.IsPassword)
    except Exception:
        return False


def _selected_text(auto):
    control = auto.GetFocusedControl()
    if control is None or _is_password(control):
        return None
    node, pattern = _text_pattern(auto, control)
    if pattern is None:
        return None
    ranges = pattern.GetSelection()
    if not ranges:
        return ""
    return "".join(r.GetText(-1) for r in ranges).strip()


def selected_text(timeout=0.5):
    """The text selected in the focused program. '' = nothing selected. None = could not tell."""
    ok, value = _run(_selected_text, timeout)
    return value if ok else None


def _rect_to_caret(rects):
    for r in rects or ():
        try:
            left, top, right, bottom = int(r.left), int(r.top), int(r.right), int(r.bottom)
        except Exception:
            continue
        if bottom > top and right >= left and (left or top):
            return left, top, bottom
    return None


def _caret_rect(auto):
    control = auto.GetFocusedControl()
    if control is None or _is_password(control):
        return None
    node, pattern = _text_pattern(auto, control)
    if pattern is None:
        return None
    # A text range that sits on the cursor. TextPattern2 knows where the cursor is; older ones use the selection.
    caret_range = None
    try:
        pattern2 = node.GetPattern(auto.PatternId.TextPattern2)
        if pattern2:
            result = pattern2.GetCaretRange()
            caret_range = result[1] if isinstance(result, tuple) else result
    except Exception:
        caret_range = None
    if caret_range is None:
        ranges = pattern.GetSelection()
        caret_range = ranges[0] if ranges else None
    if caret_range is None:
        return None
    found = _rect_to_caret(caret_range.GetBoundingRectangles())
    if found:
        return found
    # An empty range has no size. Look at the letter before the cursor, then the one after it.
    for endpoint, count in ((auto.TextPatternRangeEndpoint.Start, -1), (auto.TextPatternRangeEndpoint.End, 1)):
        probe = caret_range.Clone()
        try:
            probe.MoveEndpointByUnit(endpoint, auto.TextUnit.Character, count)
            rects = probe.GetBoundingRectangles()
        except Exception:
            continue
        found = _rect_to_caret(rects)
        if found:
            left, top, bottom = found
            if count < 0:  # the letter before the cursor: the cursor sits at its right edge
                last = rects[-1]
                left = int(last.right)
            return left, top, bottom
    return None


def caret_rect(timeout=0.3):
    """(x, top, bottom) of the text cursor in screen pixels, or None."""
    ok, value = _run(_caret_rect, timeout)
    return value if ok else None


# ---- a cached, never-blocking caret for the popup that follows the cursor --------
_cache = {"value": None, "stamp": 0.0, "window": None, "pending": False, "misses": 0}
_cache_lock = threading.Lock()


def cached_caret(window_id=None, max_age=1.2, refresh_every=0.05):
    """Returns the last UI Automation caret (fast, never waits) and asks for a fresh one in the background."""
    if _load() is None:
        return None
    now = time.monotonic()
    with _cache_lock:
        if _cache["window"] != window_id:
            _cache.update(value=None, stamp=0.0, window=window_id)
        pause = refresh_every if _cache["misses"] < 3 else 0.5  # a program that never answers is asked less often
        start = not _cache["pending"] and now - _cache["stamp"] >= pause
        if start:
            _cache["pending"] = True
        value = _cache["value"] if now - _cache["stamp"] <= max_age else None

    if start:
        def refresh():
            try:
                found = caret_rect(timeout=0.35)
            finally:
                with _cache_lock:
                    _cache["pending"] = False
                    _cache["stamp"] = time.monotonic()
                    if found is not None or _cache["window"] == window_id:
                        _cache["value"] = found
                    _cache["misses"] = 0 if found is not None else _cache["misses"] + 1
        threading.Thread(target=refresh, daemon=True, name="uia-caret").start()
    return value


# ---- what is written in the focused box (to know which text a word belongs to) ---------------------
def _field_text(auto):
    control = auto.GetFocusedControl()
    if control is None or _is_password(control):
        return None
    try:
        pattern = control.GetPattern(auto.PatternId.ValuePattern)
        if pattern:
            return str(pattern.Value or "")
    except Exception:
        pass
    node, pattern = _text_pattern(auto, control)
    if pattern is None:
        return None
    return str(pattern.DocumentRange.GetText(401) or "")


def field_text(timeout=0.4):
    """The text in the focused box (at most 401 letters), or None when it cannot be read (or is a password)."""
    ok, value = _run(_field_text, timeout)
    return value if ok else None


# ---- the box the person types in (when the program does not tell where its text cursor is) -----
def _field_rect(auto):
    control = auto.GetFocusedControl()
    if control is None or _is_password(control):
        return None
    rect = control.BoundingRectangle
    left, top, right, bottom = int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)
    if right - left < 40 or bottom - top < 12:
        return None
    return left, top, right, bottom


def field_rect(timeout=0.3):
    """(left, top, right, bottom) of the box that has the keyboard focus, in screen pixels, or None."""
    ok, value = _run(_field_rect, timeout)
    return value if ok else None


_field_cache = {"value": None, "stamp": 0.0, "window": None, "pending": False}


def cached_field(window_id=None, max_age=1.0, refresh_every=0.4):
    """The last known box of the focused field (fast, never waits); a fresh one is asked for in the background."""
    if _load() is None:
        return None
    now = time.monotonic()
    with _cache_lock:
        if _field_cache["window"] != window_id:
            _field_cache.update(value=None, stamp=0.0, window=window_id)
        start = not _field_cache["pending"] and now - _field_cache["stamp"] >= refresh_every
        if start:
            _field_cache["pending"] = True
        value = _field_cache["value"] if now - _field_cache["stamp"] <= max_age else None
    if start:
        def refresh():
            try:
                found = field_rect(timeout=0.35)
            finally:
                with _cache_lock:
                    _field_cache["pending"] = False
                    _field_cache["stamp"] = time.monotonic()
                    if found is not None or _field_cache["window"] == window_id:
                        _field_cache["value"] = found
        threading.Thread(target=refresh, daemon=True, name="uia-field").start()
    return value


# ---- where the newest text ends (when the program's text cursor is missing or stands still) ------------
def _tail_rect(auto):
    """(x, top, bottom) right after the last letter of the focused text box: where the newest word ends."""
    control = auto.GetFocusedControl()
    if control is None or _is_password(control):
        return None
    try:
        pattern = control.GetPattern(auto.PatternId.TextPattern)  # the box itself: a whole page would end far away
    except Exception:
        pattern = None
    if not pattern:
        return None
    document = pattern.DocumentRange
    end = document.Clone()
    end.MoveEndpointByRange(auto.TextPatternRangeEndpoint.Start, document, auto.TextPatternRangeEndpoint.End)
    for back in (1, 2, 3):  # the last letter may be a space or a line break, which have no size
        probe = end.Clone()
        try:
            probe.MoveEndpointByUnit(auto.TextPatternRangeEndpoint.Start, auto.TextUnit.Character, -back)
            rects = probe.GetBoundingRectangles()
        except Exception:
            continue
        for r in reversed(list(rects or ())):
            try:
                left, top, right, bottom = int(r.left), int(r.top), int(r.right), int(r.bottom)
            except Exception:
                continue
            if bottom > top and (left or top):
                return right, top, bottom
    return None


def tail_rect(timeout=0.3):
    ok, value = _run(_tail_rect, timeout)
    return value if ok else None


_tail_cache = {"value": None, "stamp": 0.0, "window": None, "pending": False}


def cached_tail(window_id=None, max_age=0.8, refresh_every=0.1):
    """The last known end of the typed text (fast, never waits); a fresh one is asked for in the background."""
    if _load() is None:
        return None
    now = time.monotonic()
    with _cache_lock:
        if _tail_cache["window"] != window_id:
            _tail_cache.update(value=None, stamp=0.0, window=window_id)
        start = not _tail_cache["pending"] and now - _tail_cache["stamp"] >= refresh_every
        if start:
            _tail_cache["pending"] = True
        value = _tail_cache["value"] if now - _tail_cache["stamp"] <= max_age else None
    if start:
        def refresh():
            found = None
            try:
                found = tail_rect(timeout=0.35)
            finally:
                with _cache_lock:
                    _tail_cache["pending"] = False
                    _tail_cache["stamp"] = time.monotonic()
                    if found is not None or _tail_cache["window"] == window_id:
                        _tail_cache["value"] = found
        threading.Thread(target=refresh, daemon=True, name="uia-tail").start()
    return value


# ---- is the focused box a password box? (never waits long: a typing thread must not hang) ---------------
def _password_now(auto):
    control = auto.GetFocusedControl()
    return control is not None and _is_password(control)


_pw_cache = {"value": False, "stamp": 0.0, "window": None, "pending": False}


def password_box(window_id=None, timeout=0.15, fresh=0.3):
    """True/False for the focused box, or None when UI Automation is not available.
    Waits at most `timeout` seconds for a program that answers slowly (0 = never wait: the last answer is
    returned and a new one is fetched in the background); then the last known answer is used."""
    if _load() is None:
        return None
    now = time.monotonic()
    with _cache_lock:
        same = _pw_cache["window"] == window_id
        if same and now - _pw_cache["stamp"] < fresh:
            return _pw_cache["value"]
        last = _pw_cache["value"] if same else False
        if timeout <= 0:
            start = not _pw_cache["pending"]
            if start:
                _pw_cache["pending"] = True
        else:
            start = False

    def store(ok, value):
        with _cache_lock:
            _pw_cache["pending"] = False
            if ok:
                _pw_cache.update(value=bool(value), stamp=time.monotonic(), window=window_id)

    if timeout <= 0:
        if start:
            def refresh():
                try:
                    ok, value = _run(_password_now, 0.4)
                except Exception:
                    ok, value = False, None
                store(ok, value)
            threading.Thread(target=refresh, daemon=True, name="uia-password").start()
        return last
    ok, value = _run(_password_now, timeout)
    store(ok, value)
    return bool(value) if ok else last
