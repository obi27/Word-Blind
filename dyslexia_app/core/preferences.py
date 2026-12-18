# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Small helpers for the extra settings: highlight colour, start with Windows,
and exporting, importing and resetting the settings file. No window code here, so it can be tested."""
import json
import os
import shutil
import sys


# name -> (colour on a light panel, colour on a dark panel, text colour on top of it)
HIGHLIGHTS = {
    "green": ("#6EE7B7", "#10B981", "#022C22"),
    "yellow": ("#FDE047", "#CA8A04", "#1C1917"),
    "blue": ("#93C5FD", "#2563EB", "#0F172A"),
    "pink": ("#F9A8D4", "#DB2777", "#1F2937"),
}
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "DyslexiaAssistant"
MAX_SETTINGS_BYTES = 20 * 1024 * 1024


def highlight_colours(name, dark):
    """(background, text) for the word being read."""
    light_bg, dark_bg, text = HIGHLIGHTS.get(name, HIGHLIGHTS["green"])
    return (dark_bg if dark else light_bg), text


def startup_command(frozen, executable, script):
    """The command Windows runs at sign-in. A built program runs itself; a script runs without a console."""
    if frozen:
        return f'"{executable}"'
    folder, name = os.path.split(executable)
    if name.lower() == "python.exe":
        executable = os.path.join(folder, "pythonw.exe")
    return f'"{executable}" "{script}"'


SHORTCUT_NAME = "Word Blind.lnk"


def start_menu_folder():
    return os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "Microsoft", "Windows",
                        "Start Menu", "Programs")


def shortcut_spec(frozen, executable, script):
    """(target, arguments, working folder) of the Start menu shortcut. A built program runs itself."""
    if frozen:
        return executable, "", os.path.dirname(executable)
    folder, name = os.path.split(executable)
    if name.lower() == "python.exe":
        executable = os.path.join(folder, "pythonw.exe")
    return executable, f'"{script}"', os.path.dirname(script)


def has_start_menu_shortcut(folder=None):
    return os.path.exists(os.path.join(folder or start_menu_folder(), SHORTCUT_NAME))


def set_start_menu_shortcut(enabled, target, args, workdir, icon, folder=None, run=None):
    """Adds or removes "Word Blind" in the current user's Start menu. True if it worked."""
    folder = folder or start_menu_folder()
    link = os.path.join(folder, SHORTCUT_NAME)
    try:
        if not enabled:
            if os.path.exists(link):
                os.remove(link)
            return True
        os.makedirs(folder, exist_ok=True)
        if run is None:
            import subprocess
            run = subprocess.run
        script = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:WB_LNK);"
                  "$s.TargetPath=$env:WB_TARGET;$s.Arguments=$env:WB_ARGS;$s.WorkingDirectory=$env:WB_DIR;"
                  "$s.IconLocation=$env:WB_ICON;$s.Description='Word Blind';$s.Save()")
        env = dict(os.environ, WB_LNK=link, WB_TARGET=target, WB_ARGS=args, WB_DIR=workdir, WB_ICON=icon)
        run(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", script], env=env, timeout=30,
            creationflags=0x08000000 if sys.platform == "win32" else 0)
        return os.path.exists(link)
    except Exception:
        return False


def _registry():
    import winreg
    return winreg


def is_autostart(reg=None):
    try:
        reg = reg or _registry()
        with reg.OpenKey(reg.HKEY_CURRENT_USER, RUN_KEY, 0, reg.KEY_READ) as key:
            reg.QueryValueEx(key, RUN_NAME)
        return True
    except Exception:
        return False


def set_autostart(enabled, command, reg=None):
    """True if it worked. Only the current user's own start-up list is touched."""
    try:
        reg = reg or _registry()
        with reg.OpenKey(reg.HKEY_CURRENT_USER, RUN_KEY, 0, reg.KEY_SET_VALUE) as key:
            if enabled:
                reg.SetValueEx(key, RUN_NAME, 0, reg.REG_SZ, command)
            else:
                try:
                    reg.DeleteValue(key, RUN_NAME)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False


def read_settings_file(path):
    """The settings in a file the person picked. Raises ValueError if it is not one of ours."""
    if os.path.getsize(path) > MAX_SETTINGS_BYTES:
        raise ValueError("too big")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or not any(k in data for k in ("language", "reading_speed", "setup_completed")):
        raise ValueError("not a settings file")
    return data


def keep_copy(path):
    """Keeps the current file next to itself as .bak before it is replaced or removed."""
    if os.path.exists(path):
        shutil.copy2(path, path + ".bak")
        return path + ".bak"
    return None


def reset_file(path):
    """Starts over. The old file is kept as '.before_reset' (not '.bak', which is read as a fallback), and an
    empty settings file stops the first-start copy of an older file from bringing the old settings back."""
    if os.path.exists(path):
        shutil.copy2(path, path + ".before_reset")
    with open(path, "w", encoding="utf-8") as f:
        f.write("{}")


def open_folder(path):
    if sys.platform == "win32":
        os.startfile(path)  # noqa
    else:
        import subprocess
        subprocess.Popen(["xdg-open", path])


# ---- order of the buttons on the floating bar ------------------------------------------------------------
TOOL_KEYS = ("read", "speak", "words", "note", "menu")


def merge_tool_order(saved):
    """The saved order, with unknown or repeated names dropped and any missing button added at the end."""
    order = []
    if isinstance(saved, (list, tuple)):
        for key in saved:
            if key in TOOL_KEYS and key not in order:
                order.append(key)
    order.extend(k for k in TOOL_KEYS if k not in order)
    return order


def move_tool(order, key, delta):
    """A new list with `key` moved one place up (-1) or down (+1); unchanged at either end."""
    order = merge_tool_order(order)
    if key not in order:
        return order
    i = order.index(key)
    j = i + (1 if delta > 0 else -1)
    if 0 <= j < len(order):
        order[i], order[j] = order[j], order[i]
    return order


# ---- order of the tabs in the notepad --------------------------------------------------------------------
TAB_KEYS = ("note", "todo", "grammar", "dict")


def merge_tab_order(saved):
    """The saved tab order, with unknown or repeated names dropped and any missing tab added at the end."""
    order = []
    if isinstance(saved, (list, tuple)):
        for key in saved:
            if key in TAB_KEYS and key not in order:
                order.append(key)
    order.extend(k for k in TAB_KEYS if k not in order)
    return order


def move_tab(order, key, delta):
    """A new list with `key` moved one place left (-1) or right (+1); unchanged at either end."""
    order = merge_tab_order(order)
    if key not in order:
        return order
    i = order.index(key)
    j = i + (1 if delta > 0 else -1)
    if 0 <= j < len(order):
        order[i], order[j] = order[j], order[i]
    return order
