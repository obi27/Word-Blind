# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Thread helpers: a queue that hands work back to the Tk window, and models that load on first use."""
import queue
import threading

from .logsetup import get_logger

LOG = get_logger("workers")


class UiQueue:
    """Worker threads call .call(fn, ...). The Tk main thread runs those calls, a few at a time.

    Tk is not safe to use from other threads, so nothing but this queue touches the window from a worker."""

    def __init__(self, root, interval_ms=25, per_tick=40):
        self.root = root
        self.interval = interval_ms
        self.per_tick = per_tick
        self.q = queue.Queue()
        self.closed = False
        self._tick()

    def call(self, fn, *args, **kwargs):
        if not self.closed:
            self.q.put((fn, args, kwargs))

    def _tick(self):
        if self.closed:
            return
        for _ in range(self.per_tick):
            try:
                fn, args, kwargs = self.q.get_nowait()
            except queue.Empty:
                break
            try:
                fn(*args, **kwargs)
            except Exception:
                LOG.exception("A queued window update failed")
        try:
            self.root.after(self.interval, self._tick)
        except Exception:
            self.closed = True

    def close(self):
        self.closed = True


class LazyResource:
    """A heavy thing (a model, an engine, an index) that is created the first time it is needed.

    get() waits for it. start() loads it in the background. on_state(name, state) is called with
    'loading', 'ready' or 'failed' so the window can show a loading notice."""

    def __init__(self, name, loader, on_state=None):
        self.name = name
        self._loader = loader
        self._on_state = on_state
        self._lock = threading.Lock()
        self._thread = None
        self.value = None
        self.state = "idle"
        self.error = None

    def _set(self, state):
        self.state = state
        if self._on_state:
            try:
                self._on_state(self.name, state)
            except Exception:
                LOG.exception("State callback failed for %s", self.name)

    def get(self):
        if self.state == "ready":
            return self.value
        with self._lock:
            if self.state == "ready":
                return self.value
            if self.state == "failed":
                return None
            self._set("loading")
            try:
                self.value = self._loader()
                self.state = "ready" if self.value is not None else "failed"
            except Exception as err:
                self.error = err
                self.value = None
                self.state = "failed"
                LOG.exception("Could not load %s", self.name)
            self._set(self.state)
            return self.value

    def start(self):
        """Begins loading in the background (does nothing if loaded, loading or failed)."""
        if self.state != "idle" or (self._thread and self._thread.is_alive()):
            return
        self._thread = threading.Thread(target=self.get, daemon=True, name="load-" + self.name)
        self._thread.start()

    def retry(self):
        with self._lock:
            if self.state == "failed":
                self.state, self.error = "idle", None
