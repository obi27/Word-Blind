# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Keyboard shortcuts that work in every program: the names, the defaults and the checks.
No window code here, so it can be tested."""

ACTIONS = ("speak", "read", "stop", "pause", "words", "pick1", "pick2", "pick3", "toggle")
DEFAULTS = {
    "speak": "ctrl+shift+space",
    "read": "ctrl+alt+r",
    "stop": "ctrl+alt+s",
    "pause": "ctrl+alt+p",
    "words": "ctrl+alt+d",
    "pick1": "alt+z",
    "pick2": "alt+x",
    "pick3": "alt+c",
    "toggle": "ctrl+alt+w",
}
MODIFIERS = ("ctrl", "alt", "shift", "windows")
_ALIASES = {"control": "ctrl", "left ctrl": "ctrl", "right ctrl": "ctrl", "left alt": "alt", "right alt": "alt",
            "alt gr": "alt", "left shift": "shift", "right shift": "shift", "win": "windows", "left windows": "windows",
            "right windows": "windows", "cmd": "windows", "super": "windows", "escape": "esc", "spacebar": "space",
            "return": "enter"}
# Combinations other programs rely on: taking them over would break copy, paste, closing windows and so on
RESERVED = {"ctrl+c", "ctrl+v", "ctrl+x", "ctrl+z", "ctrl+y", "ctrl+a", "ctrl+s", "ctrl+p", "ctrl+f", "ctrl+w",
            "ctrl+n", "ctrl+o", "ctrl+q", "ctrl+shift+esc", "alt+f4", "alt+tab", "ctrl+alt+delete",
            "ctrl+alt+del", "windows+l", "windows+d", "windows+e", "windows+r", "windows+tab"}


def normalize(text):
    """'Control + Alt + R' -> 'ctrl+alt+r'. Modifiers first, in a fixed order. '' if nothing usable."""
    parts = []
    for part in str(text or "").lower().replace(" + ", "+").split("+"):
        part = _ALIASES.get(part.strip(), part.strip())
        if part and part not in parts:
            parts.append(part)
    mods = [m for m in MODIFIERS if m in parts]
    keys = [p for p in parts if p not in MODIFIERS]
    if len(keys) != 1:
        return ""
    return "+".join(mods + keys)


def validate(combo, action, current):
    """None if the combination can be used, otherwise a short code: empty, no_key, too_plain, reserved, taken."""
    combo = normalize(combo)
    if not combo:
        return "no_key"
    mods = [p for p in combo.split("+") if p in MODIFIERS]
    key = combo.split("+")[-1]
    if not mods and not (key.startswith("f") and key[1:].isdigit()):
        return "too_plain"  # a bare letter would fire while typing
    if mods == ["shift"]:
        return "too_plain"
    if combo in RESERVED:
        return "reserved"
    for other, value in current.items():
        if other != action and value == combo:
            return "taken"
    return None


def merge(saved):
    """The saved shortcuts over the defaults. An action saved as '' stays off."""
    result = dict(DEFAULTS)
    if isinstance(saved, dict):
        for action in ACTIONS:
            if action in saved:
                value = saved[action]
                if value == "":
                    result[action] = ""
                elif action.startswith("pick") and value in ("alt+1", "alt+2", "alt+3", "ctrl+shift+1", "ctrl+shift+2", "ctrl+shift+3"):
                    pass  # older defaults (Alt+digit typed the digit; Ctrl+Shift+digit was hard to press): the new default replaces them
                else:
                    combo = normalize(value)
                    if combo and validate(combo, action, {}) in (None, "reserved") and combo not in RESERVED:
                        result[action] = combo
    # two actions on the same combination: the later one is switched off instead of fighting
    seen = set()
    for action in ACTIONS:
        combo = result[action]
        if combo and combo in seen:
            result[action] = ""
        elif combo:
            seen.add(combo)
    return result


def display(combo):
    """'ctrl+alt+r' -> 'Ctrl+Alt+R'; an off shortcut shows as a dash."""
    if not combo:
        return "—"
    return "+".join(p.capitalize() if len(p) > 1 else p.upper() for p in combo.split("+"))
