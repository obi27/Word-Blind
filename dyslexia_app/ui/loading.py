# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""A small notice near the toolbar while a heavy part (speech model, text recognition) loads on first use."""
import tkinter as tk


class LoadingNotice:
    def __init__(self, root, labels, failed_labels=None):
        self.root = root
        self.labels = labels            # name -> text shown while loading
        self.failed = failed_labels or {}
        self.active = {}
        self.win = None
        self.label = None
        self._hide_id = None

    def update(self, name, state):
        """Call on the Tk thread."""
        if state == "loading":
            self.active[name] = self._label(name)
        elif state in ("ready", "failed", "fallback"):
            self.active.pop(name, None)
        if self.active:
            self._show("⏳  " + " • ".join(self.active.values()) + " …", "#0F172A", "#E2E8F0")
        elif state in ("failed", "fallback"):
            key = name if state == "failed" else name + ":fallback"
            self._show("⚠  " + self._label(key, failed=True), "#7F1D1D", "#FEE2E2")
            self._hide_later(5000)
        else:
            self._hide()

    def _label(self, name, failed=False):
        source = self.failed if failed else self.labels
        text = source(name) if callable(source) else source.get(name)
        return text or name

    def _ensure(self):
        if self.win is not None and self.win.winfo_exists():
            return
        self.win = tk.Toplevel(self.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.label = tk.Label(self.win, font=("Segoe UI", 9, "bold"), padx=12, pady=6)
        self.label.pack()

    def _show(self, text, bg, fg):
        try:
            self._ensure()
            if self._hide_id is not None:
                self.root.after_cancel(self._hide_id)
                self._hide_id = None
            self.label.config(text=text, bg=bg, fg=fg)
            self.win.configure(bg=bg)
            self.win.update_idletasks()
            x = self.root.winfo_x()
            y = self.root.winfo_y() + self.root.winfo_height() + 6
            self.win.geometry(f"+{max(0, x)}+{max(0, y)}")
            self.win.deiconify()
        except Exception:
            pass

    def _hide_later(self, ms):
        try:
            self._hide_id = self.root.after(ms, self._hide)
        except Exception:
            pass

    def _hide(self):
        self._hide_id = None
        try:
            if self.win is not None and self.win.winfo_exists():
                self.win.withdraw()
        except Exception:
            pass
