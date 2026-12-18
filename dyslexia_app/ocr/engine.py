# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""RapidOCR is created the first time a picture is read, not when the program starts."""
from ..core.workers import LazyResource


def _create():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR()


def make_lazy_engine(on_state=None):
    return LazyResource("text recognition", _create, on_state=on_state)
