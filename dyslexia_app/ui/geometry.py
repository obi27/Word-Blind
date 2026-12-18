# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Window placement helpers (pure functions, easy to test)."""


def clamp_into(x, y, width, height, area):
    """Moves a window so it lies fully inside area = (left, top, right, bottom)."""
    left, top, right, bottom = area
    return (max(left, min(x, right - width)), max(top, min(y, bottom - height)))


def limit_right(x, width, right, overhang=24):
    """The grip of the floating bar sits on its left side, so a drag to the right used to push the whole bar
    off the screen. The bar may reach the right edge (and a little past it, for the rounded corner), no further."""
    return min(x, right - width + overhang)


def glide_points(start, end, steps=(0.4, 0.7, 0.9, 1.0)):
    """The positions a window passes on its way from start to end."""
    (sx, sy), (ex, ey) = start, end
    return [(round(sx + (ex - sx) * s), round(sy + (ey - sy) * s)) for s in steps]


def place_inline(x, top, bottom, width, height, area, gap=26, above=False):
    """Mini suggestions next to the line being typed. Default: just BELOW the line, starting at the text cursor.
    With above=True: just ABOVE the line. Either way with no room on that side they go to the other side."""
    left, upper, right, lower = area
    px = x - 4
    below = bottom + 6
    over = top - height - 4
    if above:
        py = over if over >= upper else below
    else:
        py = below
        if py + height > lower:
            py = top - height - 6
            if py < upper:
                py = upper
    return (max(left, min(px, right - width)), max(upper, min(py, lower - height)))


def dock_position(field, est_x, width, height, area, above=False):
    """Mini suggestions when the text cursor is unknown: docked to the box the person types in, never on top of
    its text. Just under the box; with no room under it just above it; a box that fills the screen: inside it at
    the bottom. A one-line box lets them follow the typing sideways; in a tall box they stay at its left edge."""
    left, top, right, bottom = field
    upper, lower = area[1], area[3]
    x = est_x if bottom - top <= 60 else left + 8
    x = max(left, min(x, right - width))
    if above and top - 4 - height >= upper:
        y = top - 4 - height
    elif bottom + 4 + height <= lower:
        y = bottom + 4
    elif top - 4 - height >= upper:
        y = top - 4 - height
    elif right + 4 + width <= area[2]:
        # No room above or below: beside the box, never on top of its text
        x, y = right + 4, bottom - height - 8
    elif left - 4 - width >= area[0]:
        x, y = left - 4 - width, bottom - height - 8
    else:
        y = bottom - height - 8
    return (max(area[0], min(x, area[2] - width)), max(upper, min(y, lower - height)))


def clip_field(field, window):
    """The part of a text box that is really visible: a long note can grow past the bottom of the program's
    window, and the strip must follow the visible end of the box, not an edge that lies off screen.
    field and window are (left, top, right, bottom); the box is returned unchanged when it does not overlap."""
    if not window:
        return field
    left, top = max(field[0], window[0]), max(field[1], window[1])
    right, bottom = min(field[2], window[2]), min(field[3], window[3])
    if right - left < 40 or bottom - top < 12:
        return field
    return left, top, right, bottom


def typed_columns(cols, last_len, typed_len, new_word=False, finished_len=0):
    """How many letters to the right of its starting point the text cursor is now. Within one word it changes
    with the letters typed or erased; a finished word (typed out or inserted from the list) adds its space."""
    if new_word:
        return cols + (finished_len - last_len) + 1 + typed_len
    return cols + (typed_len - last_len)


def follow_caret(state, caret, cols):
    """Where the text cursor most likely is, as (state, (x, top, bottom)).

    Some programs (browser address bars, for one) report a text cursor that stands still while the person
    types, so the suggestions ended up on top of the text. When letters were typed but the reported cursor
    did not move, the place is worked out from the number of letters instead. A cursor that does move is
    always believed, and it also teaches how wide a letter is."""
    if caret is None:
        if state is None:
            return None, None
        caret = state["seen"]
    x, top, bottom = caret
    height = max(1, bottom - top)
    if state is None or abs(top - state["seen"][1]) > height // 2:  # first sight, or another line
        return {"seen": caret, "cols": cols, "char_w": max(6.0, height * 0.5)}, caret
    moved_cols = cols - state["cols"]
    seen_x = state["seen"][0]
    if x != seen_x:
        char_w = state["char_w"]
        if moved_cols and 3 <= (x - seen_x) / moved_cols <= 40:
            char_w = (x - seen_x) / moved_cols
        return {"seen": caret, "cols": cols, "char_w": char_w}, caret
    if not moved_cols:
        return state, caret
    return state, (max(0, seen_x + round(moved_cols * state["char_w"])), top, bottom)


def fit_font_size(text, max_width, measure, sizes=(9, 8, 7, 6)):
    """The largest letter size at which text is no wider than max_width. measure(text, size) gives the
    width in pixels; when even the smallest size is too wide, the smallest is used."""
    for size in sizes:
        if measure(text, size) <= max_width:
            return size
    return sizes[-1]


def wrap_caret(caret, field, margin=8):
    """A cursor worked out from counting letters runs straight on to the right, but a text box wraps its lines.
    Folds such a guess back into the box: the line it is really on, one line height further down per wrap.
    A one-line box does not wrap, and a guess inside the box is left alone."""
    if not caret or not field:
        return caret
    x, top, bottom = caret
    left, ftop, right, fbottom = field
    line = max(12, bottom - top)
    usable = right - left - 2 * margin
    if usable < 60 or fbottom - ftop < 2 * line or x <= right - margin:
        return caret
    start = left + margin
    over = x - start
    lines = int(over // usable)
    return int(start + over - lines * usable), top + lines * line, bottom + lines * line


def grow_box(field, caret, pad=8):
    """The text box as it will be a moment from now: when the guessed cursor has wrapped below the box's bottom,
    the program has not yet reported the taller box, but it is on its way. Gives the box that reaches below it."""
    if not field or not caret:
        return field
    wrapped = wrap_caret(caret, field)
    if wrapped and wrapped[2] + pad > field[3]:
        return field[0], field[1], field[2], wrapped[2] + pad
    return field


def pick_line(est, tail, recent=False):
    """Which line the mini strip belongs to. est is the cursor as reported or guessed, tail is where the typed text
    ends (both (x, top, bottom) or None). A cursor a line or so above the end of the text is behind (the text just
    wrapped, or a word was just picked), and one below the end of the text is wrong; both give the end of the
    text. Right after a picked word more lag is allowed. Otherwise the cursor wins, so clicking in the middle of
    a text moves the strip there."""
    if not tail:
        return est
    if not est:
        return tail
    line = max(12, tail[2] - tail[1])
    gap = tail[1] - est[1]  # above zero: the cursor is above the end of the text
    if 0 < gap <= (4 if recent else 1.5) * line or gap < -2.5 * line:
        return tail
    return est


def place_side(x, top, bottom, width, height, area, gap=10):
    """Mini suggestions BESIDE the text cursor: on the same line, just to the right of it, centred on the line. They
    move along with every letter typed. Where the text cursor is next to the right edge of the screen they sit
    above the line instead."""
    left, upper, right, lower = area
    px = x + gap
    if px + width > right:
        return place_inline(x, top, bottom, width, height, area, above=True)
    py = top + (bottom - top - height) // 2
    return (max(left, px), max(upper, min(py, lower - height)))


def dock_side(field, caret, width, height, area, trusted=True):
    """Side placement when the text cursor is only guessed. A one-line box (a search bar): right of the guessed
    cursor. A tall box: outside its right edge on the guessed line (else outside its left edge, else above it),
    so the strip never lies on the text. When the cursor is only a guess (trusted=False) a one-line box is treated
    like a tall one: the strip stays outside the box, because a wrong guess would put it on the typed text."""
    left, top, right, bottom = field
    x, ctop, cbottom = caret
    if bottom - top <= 60 and trusted:
        return place_side(max(left, min(x, right)), ctop, cbottom, width, height, area)
    py = max(area[1], min(ctop + (cbottom - ctop - height) // 2, area[3] - height))
    py = max(top, min(py, max(top, bottom - height)))
    if right + 6 + width <= area[2]:
        return right + 6, py
    if left - 6 - width >= area[0]:
        return left - 6 - width, py
    return dock_position(field, x, width, height, area, above=True)


def nudge_caret(caret, nudge, now):
    """Right after a word is picked the program has not typed it yet, so its cursor still stands where it was.
    nudge = (x before, line top, distance the word moves the cursor, valid until). While the reported cursor is
    still on that line and short of where the word will take it, the cursor is taken to be there already, so the
    strip moves on at once. Returns (caret, nudge); nudge is None when it has done its job or ran out."""
    if not nudge or not caret:
        return caret, nudge
    base_x, base_top, delta, until = nudge
    if now > until:
        return caret, None
    predicted = base_x + delta
    if abs(caret[1] - base_top) <= max(12, caret[2] - caret[1]) // 2 and caret[0] < predicted - 4:
        return (int(predicted), caret[1], caret[2]), nudge
    return caret, None
