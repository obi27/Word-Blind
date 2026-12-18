# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""The character a key press really produces (with Shift and AltGr, on the active keyboard layout).

The 'keyboard' library names a key by its plain label (Shift+8 is just '8'), so it cannot tell that the
user typed '*' or '?'. This asks Windows instead, without disturbing dead keys."""
import sys

WILDCARDS = "*?#"


def typed_char(scan_code, shift=False, altgr=False):
    """Returns the single character produced, or ''."""
    if sys.platform != "win32" or not isinstance(scan_code, int):
        return ""
    try:
        import ctypes
        user32 = ctypes.windll.user32
        user32.GetKeyboardLayout.restype = ctypes.c_void_p
        layout = user32.GetKeyboardLayout(user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None))
        user32.MapVirtualKeyExW.restype = ctypes.c_uint
        vk = user32.MapVirtualKeyExW(scan_code, 3, ctypes.c_void_p(layout))  # MAPVK_VSC_TO_VK_EX
        if not vk:
            return ""
        state = (ctypes.c_ubyte * 256)()
        if shift:
            state[0x10] = 0x80
        if altgr:
            state[0x11] = 0x80  # Ctrl
            state[0x12] = 0x80  # Alt
        buf = ctypes.create_unicode_buffer(8)
        n = user32.ToUnicodeEx(vk, scan_code, state, buf, 8, 0x4, ctypes.c_void_p(layout))  # 0x4: keep dead keys
        return buf.value[0] if n == 1 else ""
    except Exception:
        return ""
