# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""The PDF reader: open a PDF, move page by page, click a sentence to hear it read from there."""
import re
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ..audio.pauses import LEVELS
from ..core.logsetup import get_logger
from ..integrations import pdf as pdf_tools

LOG = get_logger("pdfwindow")


class PdfReaderWindow:
    """Needs from the app (the 'host'):
        host.root, host.tts, host.ui (queue with .call), host._tr(key), host._is_dark(), host.comfort,
        host.chunker(text) -> (words, [(start, end)]), host.pause_level (str) and host.set_pause_level(str)."""

    def __init__(self, host, path=None):
        self.host = host
        self.doc = None
        self.page = 0
        self.words, self.chunks, self.spans = [], [], []
        self.page_text = ""
        self.offset = 0          # index of the first word being read, inside the page
        self.reading_text = None  # the exact text handed to the voice
        self.reading = False
        self.font_size = 14
        self._closed = False
        self._build()
        if path:
            self.open_path(path)
        else:
            self.choose_file()

    # ---- window ---------------------------------------------------------
    def _build(self):
        h, tr = self.host, self.host._tr
        dark = h._is_dark()
        self.bg = "#0F172A" if dark else "#FFFFFF"
        self.fg = "#F1F5F9" if dark else "#1F2937"
        bar_bg = "#1E293B" if dark else "#F1F5F9"
        btn_bg = "#334155" if dark else "#E2E8F0"
        btn_fg = "#F1F5F9" if dark else "#1F2937"
        self.win = tk.Toplevel(h.root)
        self.win.title(tr("pdf_title"))
        self.win.geometry("720x620")
        self.win.configure(bg=bar_bg)
        self.win.protocol("WM_DELETE_WINDOW", self.close)

        def button(parent, text, command, width=None):
            b = tk.Button(parent, text=text, command=command, font=("Segoe UI", 9, "bold"), bg=btn_bg, fg=btn_fg,
                          relief="flat", padx=8, pady=3, cursor="hand2", width=width)
            b.pack(side="left", padx=2)
            return b

        top = tk.Frame(self.win, bg=bar_bg, pady=6, padx=8)
        top.pack(fill="x")
        button(top, tr("pdf_open"), self.choose_file)
        button(top, "◀", lambda: self.go(self.page - 1), 3)
        self.page_var = tk.StringVar(value="1")
        entry = tk.Entry(top, textvariable=self.page_var, width=4, justify="center", font=("Segoe UI", 10, "bold"))
        entry.pack(side="left", padx=2)
        entry.bind("<Return>", lambda e: self._go_typed())
        self.count_lbl = tk.Label(top, text="/ –", bg=bar_bg, fg=btn_fg, font=("Segoe UI", 10, "bold"))
        self.count_lbl.pack(side="left")
        button(top, "▶", lambda: self.go(self.page + 1), 3)
        button(top, "A+", lambda: self._font(2), 3).pack_configure(side="right")
        button(top, "A−", lambda: self._font(-2), 3).pack_configure(side="right")

        self.text = tk.Text(self.win, wrap="word", bg=self.bg, fg=self.fg, relief="flat", padx=18, pady=12,
                            font=(h.comfort.get("font", "Verdana"), self.font_size), spacing2=6, cursor="hand2",
                            insertwidth=0, highlightthickness=0)
        scroll = ttk.Scrollbar(self.win, command=self.text.yview)
        self.text.config(yscrollcommand=scroll.set)
        bottom = tk.Frame(self.win, bg=bar_bg, pady=6, padx=8)
        bottom.pack(side="bottom", fill="x")
        scroll.pack(side="right", fill="y")
        self.text.pack(fill="both", expand=True)
        self.text.tag_configure("sentence", background="#1E3A5F" if dark else "#DBEAFE")
        self.text.tag_configure("word", background="#10B981", foreground="#022C22")
        self.text.tag_raise("word")
        self.text.bind("<Button-1>", self._on_click)
        self.text.bind("<Key>", lambda e: "break" if e.keysym not in ("Left", "Right", "Up", "Down", "Prior", "Next") else None)

        self.read_btn = button(bottom, tr("pdf_read"), self.toggle_read)
        button(bottom, "⏸", self.host.tts.toggle_pause, 3)
        button(bottom, "■", self.stop, 3)
        self.next_var = tk.BooleanVar(value=True)
        tk.Checkbutton(bottom, text=tr("pdf_continue"), variable=self.next_var, bg=bar_bg, fg=btn_fg,
                       selectcolor=bar_bg, activebackground=bar_bg, font=("Segoe UI", 9)).pack(side="left", padx=8)
        self.pause_box = ttk.Combobox(bottom, state="readonly", width=9,
                                      values=[tr("pause_" + k) for k in LEVELS])
        self.pause_box.pack(side="right", padx=2)
        self.pause_box.current(list(LEVELS).index(h.pause_level))
        self.pause_box.bind("<<ComboboxSelected>>", self._on_pause)
        tk.Label(bottom, text=tr("pause_label"), bg=bar_bg, fg=btn_fg, font=("Segoe UI", 9)).pack(side="right")
        self.status = tk.Label(self.win, text="", anchor="w", bg=bar_bg, fg=btn_fg, font=("Segoe UI", 9), padx=10)
        self.status.pack(side="bottom", fill="x")

    def _font(self, delta):
        self.font_size = max(10, min(30, self.font_size + delta))
        self.text.config(font=(self.host.comfort.get("font", "Verdana"), self.font_size))

    def _on_pause(self, _event=None):
        self.host.set_pause_level(list(LEVELS)[self.pause_box.current()])

    # ---- opening --------------------------------------------------------
    def choose_file(self):
        path = filedialog.askopenfilename(parent=self.win, title=self.host._tr("pdf_open"),
                                          filetypes=[("PDF", "*.pdf"), ("*", "*.*")])
        if path:
            self.open_path(path)

    def open_path(self, path):
        self.stop()
        self.status.config(text=self.host._tr("pdf_loading"))

        def work():
            try:
                doc = pdf_tools.PdfDocument(path)
                first = doc.first_page_with_text()
                if first is None:
                    raise pdf_tools.PdfError("no_text")
                self.host.ui.call(self._opened, doc, first)
            except pdf_tools.PdfError as err:
                self.host.ui.call(self._open_failed, err.key)
            except Exception:
                LOG.exception("Opening the PDF failed")
                self.host.ui.call(self._open_failed, "unreadable")
        threading.Thread(target=work, daemon=True, name="pdf-open").start()

    def _open_failed(self, key):
        if self._closed:
            return
        self.status.config(text="")
        messagebox.showwarning(self.host._tr("pdf_title"), self.host._tr("pdf_err_" + key), parent=self.win)

    def _opened(self, doc, first):
        if self._closed:
            return
        self.doc = doc
        self.win.title(f"{self.host._tr('pdf_title')} – {doc.name}")
        self.count_lbl.config(text=f"/ {doc.page_count}")
        self.go(first)

    # ---- pages ----------------------------------------------------------
    def _go_typed(self):
        try:
            self.go(int(self.page_var.get()) - 1)
        except ValueError:
            self.page_var.set(str(self.page + 1))

    def go(self, index, keep_reading=False):
        if self.doc is None or not (0 <= index < self.doc.page_count):
            return
        if not keep_reading:
            self.stop()
        self.page = index
        self.page_var.set(str(index + 1))
        text = self.doc.page_text(index)
        self.page_text = text
        self.words, self.chunks = self.host.chunker(text)
        self.spans = [m.span() for m in re.finditer(r"\S+", text)]
        self.text.config(state="normal")
        self.text.delete("1.0", tk.END)
        self.text.insert("1.0", text if text.strip() else self.host._tr("pdf_empty_page"))
        self.text.yview_moveto(0)
        self.status.config(text="")

    # ---- reading --------------------------------------------------------
    def _word_at(self, event):
        index = self.text.index(f"@{event.x},{event.y}")
        offset = len(self.text.get("1.0", index))
        for i, (a, b) in enumerate(self.spans):
            if a <= offset < b:
                return i
        # between words: the nearest word that follows
        for i, (a, _b) in enumerate(self.spans):
            if a >= offset:
                return i
        return None

    def _sentence_start(self, word_index):
        for a, b in self.chunks:
            if a <= word_index < b:
                return a
        return word_index

    def _on_click(self, event):
        i = self._word_at(event)
        if i is not None:
            self.read_from(self._sentence_start(i))
        return "break"

    def toggle_read(self):
        if self.reading:
            self.stop()
        else:
            self.read_from(0)

    def read_from(self, word_index):
        if not self.words:
            return
        tts = self.host.tts
        tts.stop()
        self.offset = word_index
        start_char = self.spans[word_index][0] if word_index < len(self.spans) else 0
        self.reading_text = self.page_text[start_char:]
        self.reading = True
        self.read_btn.config(text="■ " + self.host._tr("stop_lbl"))
        self.host.pdf_reading_text = self.reading_text
        tts.speak(self.reading_text, on_finish=lambda: self.host.ui.call(self._finished))

    def stop(self):
        was = self.reading
        self.reading = False
        self.reading_text = None
        self.host.pdf_reading_text = None
        try:
            self.read_btn.config(text=self.host._tr("pdf_read"))
            self.text.tag_remove("word", "1.0", tk.END)
            self.text.tag_remove("sentence", "1.0", tk.END)
        except Exception:
            pass
        if was:
            self.host.tts.stop()

    def _finished(self):
        if self._closed or not self.reading:
            return
        self.reading = False
        self.read_btn.config(text=self.host._tr("pdf_read"))
        if self.next_var.get() and self.doc is not None:
            following = self.doc.first_page_with_text(self.page + 1, limit=self.doc.page_count)
            if following is not None:
                self.go(following, keep_reading=True)
                self.read_from(0)

    def owns(self, full_text):
        return self.reading_text is not None and full_text == self.reading_text

    def on_progress(self, local_index):
        """The voice reached word number 'local_index' of the text it was given."""
        if self._closed or not self.reading or local_index < 0:
            return
        i = self.offset + local_index
        if i >= len(self.spans):
            return
        a, b = self.spans[i]
        self.text.tag_remove("word", "1.0", tk.END)
        self.text.tag_add("word", f"1.0+{a}c", f"1.0+{b}c")
        self.text.tag_remove("sentence", "1.0", tk.END)
        for s, e in self.chunks:
            if s <= i < e and s < len(self.spans) and e - 1 < len(self.spans):
                self.text.tag_add("sentence", f"1.0+{self.spans[s][0]}c", f"1.0+{self.spans[e - 1][1]}c")
                break
        self.text.see(f"1.0+{a}c")

    def close(self):
        self._closed = True
        try:
            self.stop()
        finally:
            try:
                self.host.pdf_window = None
                self.win.destroy()
            except Exception:
                pass
