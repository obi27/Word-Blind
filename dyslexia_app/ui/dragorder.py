# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""A short list of items the person can put in a new order by dragging, like the lists in Google Keep.

Each row has a handle (the dots), the name, and two small arrows for people who prefer pressing to dragging.
While a row is dragged the other rows make room at once; the new order is reported when the mouse is let go.
"""
import tkinter as tk


class DragOrderList(tk.Frame):
    def __init__(self, parent, order, label_for, on_change, move, bg, fg, border, accent, font=("Segoe UI", 11, "bold")):
        super().__init__(parent, bg=bg)
        self.order = list(order)
        self._label_for = label_for
        self._on_change = on_change
        self._move = move
        self._bg, self._fg, self._border, self._accent, self._font = bg, fg, border, accent, font
        self._rows = {}
        self._nums = {}
        self._arrows = {}
        self._drag = None
        self.rebuild()

    # ---- building ------------------------------------------------------------------------------------
    def rebuild(self):
        for child in self.winfo_children():
            child.destroy()
        self._rows, self._nums, self._arrows = {}, {}, {}
        for key in self.order:
            row = tk.Frame(self, bg=self._bg, highlightbackground=self._border, highlightthickness=1, padx=6, pady=3)
            handle = tk.Label(row, text="⠿", font=("Segoe UI", 14, "bold"), fg=self._accent, bg=self._bg, cursor="fleur")
            handle.pack(side="left", padx=(0, 6))
            num = tk.Label(row, text="", font=self._font, fg=self._fg, bg=self._bg, width=3, anchor="w", cursor="fleur")
            num.pack(side="left")
            name = tk.Label(row, text=self._label_for(key), font=self._font, fg=self._fg, bg=self._bg, cursor="fleur")
            name.pack(side="left")
            buttons = {}
            for arrow, delta in (("▼", 1), ("▲", -1)):
                b = tk.Button(row, text=arrow, command=lambda k=key, d=delta: self._press_arrow(k, d),
                              font=("Segoe UI", 10, "bold"), fg=self._fg, bg=self._bg, relief="flat",
                              highlightbackground=self._border, highlightthickness=1, width=3, cursor="hand2")
                b.pack(side="right", padx=(3, 0))
                buttons[delta] = b
            for w in (row, handle, num, name):
                w.bind("<ButtonPress-1>", lambda e, k=key: self._start(k))
                w.bind("<B1-Motion>", self._motion)
                w.bind("<ButtonRelease-1>", self._finish)
            self._rows[key] = row
            self._nums[key] = (num, handle, name)
            self._arrows[key] = buttons
        self._relayout()

    def _relayout(self):
        for row in self._rows.values():
            row.pack_forget()
        last = len(self.order) - 1
        for pos, key in enumerate(self.order):
            self._rows[key].pack(fill="x", pady=2)
            self._nums[key][0].config(text=f"{pos + 1}.")
            self._arrows[key][1].config(state="normal" if pos < last else "disabled")
            self._arrows[key][-1].config(state="normal" if pos > 0 else "disabled")

    def set_order(self, order):
        self.order = list(order)
        self.rebuild()

    # ---- the arrows ----------------------------------------------------------------------------------
    def _press_arrow(self, key, delta):
        new = list(self._move(list(self.order), key, delta))
        if new == self.order:
            return
        self.order = new
        self._on_change(list(new))
        self.after_idle(self.rebuild)  # not while the pressed button is still being handled

    # ---- dragging ------------------------------------------------------------------------------------
    def _paint(self, key, lifted):
        color = self._accent if lifted else self._border
        row = self._rows[key]
        row.config(highlightbackground=color, highlightthickness=2 if lifted else 1)

    def _start(self, key):
        self._drag = {"key": key, "from": list(self.order)}
        self._paint(key, True)

    def _target_index(self, y_root, key):
        others = [k for k in self.order if k != key]
        index = 0
        for k in others:
            row = self._rows[k]
            if row.winfo_rooty() + row.winfo_height() / 2 < y_root:
                index += 1
        return others, index

    def _motion(self, event):
        if not self._drag:
            return
        key = self._drag["key"]
        others, index = self._target_index(event.y_root, key)
        new = others[:index] + [key] + others[index:]
        if new != self.order:
            self.order = new
            self._relayout()

    def _finish(self, _event=None):
        if not self._drag:
            return
        key, before = self._drag["key"], self._drag["from"]
        self._drag = None
        if key in self._rows:
            self._paint(key, False)
        if self.order != before:
            self._on_change(list(self.order))
