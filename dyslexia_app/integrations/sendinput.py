# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Types text into the active program with Windows SendInput (Unicode), so no clipboard is needed.

Every character is sent as a Unicode key event, so letters like æ ø å work on any keyboard layout.
Returns False if Windows refused (for example when the other program runs as administrator), and the
caller then uses the clipboard method instead."""
import ctypes
import sys

from ..core.logsetup import get_logger

LOG = get_logger("sendinput")

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
VK_BACK, VK_TAB, VK_RETURN = 0x08, 0x09, 0x0D

if sys.platform == "win32":
    from ctypes import wintypes

    ULONG_PTR = ctypes.c_size_t

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]

    class _InputUnion(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]

    class INPUT(ctypes.Structure):
        _anonymous_ = ("u",)
        _fields_ = [("type", wintypes.DWORD), ("u", _InputUnion)]


def available():
    return sys.platform == "win32"


def build_events(text):
    """The (virtual key, scan code, flags) triples for 'text'. Pure function, so it can be tested anywhere."""
    events = []
    data = (text or "").replace("\r\n", "\n").replace("\r", "\n").encode("utf-16-le")
    for i in range(0, len(data), 2):
        unit = data[i] | (data[i + 1] << 8)
        if unit == 0x0A:
            events += [(VK_RETURN, 0, 0), (VK_RETURN, 0, KEYEVENTF_KEYUP)]
        elif unit == 0x09:
            events += [(VK_TAB, 0, 0), (VK_TAB, 0, KEYEVENTF_KEYUP)]
        else:
            events += [(0, unit, KEYEVENTF_UNICODE), (0, unit, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)]
    return events


def _send(events):
    if sys.platform != "win32" or not events:
        return False
    array = (INPUT * len(events))()
    for i, (vk, scan, flags) in enumerate(events):
        array[i].type = INPUT_KEYBOARD
        array[i].ki = KEYBDINPUT(vk, scan, flags, 0, 0)
    sent = ctypes.windll.user32.SendInput(len(events), array, ctypes.sizeof(INPUT))
    if sent != len(events):
        LOG.warning("SendInput accepted %s of %s events (error %s)", sent, len(events),
                    ctypes.get_last_error())
        return False
    return True


def type_text(text, chunk=200):
    """Types 'text'. True if Windows accepted every key event."""
    events = build_events(text)
    if not events:
        return True
    for i in range(0, len(events), chunk * 2):
        if not _send(events[i:i + chunk * 2]):
            return False
    return True


def press_backspace(count):
    events = []
    for _ in range(max(0, count)):
        events += [(VK_BACK, 0, 0), (VK_BACK, 0, KEYEVENTF_KEYUP)]
    return _send(events) if events else True
