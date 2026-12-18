# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Turns logo_dark.png and logo_light.png into sharp icons (app.ico, app_light.ico): less empty border, and every icon size drawn from the original."""
import os
import sys
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

here = os.path.dirname(os.path.abspath(__file__))
SIZES = [16, 20, 24, 32, 40, 48, 64, 72, 96, 128, 256]


def rounded_logo(path):
    """Trims the empty border and rounds the corners, keeping the original resolution."""
    logo = Image.open(path).convert("RGBA")
    background = logo.getpixel((2, 2))

    # Trim the empty border so the drawing is bigger, and therefore clearer, in small icons
    difference = ImageChops.difference(logo.convert("RGB"), Image.new("RGB", logo.size, background[:3]))
    box = difference.convert("L").point(lambda v: 255 if v > 12 else 0).getbbox() or (0, 0) + logo.size
    art = logo.crop(box)
    side = int(max(art.size) * 1.12)
    square = Image.new("RGBA", (side, side), background)
    square.alpha_composite(art, ((side - art.width) // 2, (side - art.height) // 2))

    # Rounded corners, drawn large and scaled down so the edge is smooth
    mask = Image.new("L", (side * 4, side * 4), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, side * 4 - 1, side * 4 - 1), radius=side * 4 // 6, fill=255)
    square.putalpha(ImageChops.multiply(square.getchannel("A"), mask.resize((side, side), Image.LANCZOS)))
    return square


def cut_out(path):
    """The drawing alone on a transparent square (soft edge), as big as the square allows."""
    logo = Image.open(path).convert("RGBA")
    background = logo.getpixel((2, 2))
    difference = ImageChops.difference(logo.convert("RGB"), Image.new("RGB", logo.size, background[:3])).convert("L")
    mask = difference.point(lambda v: 0 if v < 10 else min(255, (v - 10) * 6))
    mask = mask.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(2))  # fills the dark gaps inside the drawing
    box = mask.point(lambda v: 255 if v > 40 else 0).getbbox() or (0, 0) + logo.size
    art = logo.crop(box)
    art.putalpha(mask.crop(box))
    side = max(art.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.alpha_composite(art, ((side - art.width) // 2, (side - art.height) // 2))
    return square


def small_icon(cutout, size):
    """For 16-32 px (taskbar, title bar): no dark tile around it, brighter colours, and a thin dark outline so it
    stays readable on both a dark and a light taskbar."""
    inner = size - 2  # one pixel of room for the outline on each side
    art = cutout.resize((inner, inner), Image.LANCZOS)
    art = ImageEnhance.Color(art).enhance(1.35)
    art = ImageEnhance.Contrast(art).enhance(1.15)
    alpha = art.getchannel("A")
    art = art.filter(ImageFilter.UnsharpMask(radius=0.7, percent=70, threshold=1))
    art.putalpha(alpha)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    outline_alpha = Image.new("L", (size, size), 0)
    outline_alpha.paste(alpha.point(lambda v: 255 if v > 30 else 0), (1, 1))
    outline_alpha = outline_alpha.filter(ImageFilter.MaxFilter(3)).point(lambda v: min(255, v * 2 // 3 + (v > 0) * 60))
    outline = Image.new("RGBA", (size, size), (11, 16, 32, 255))
    outline.putalpha(outline_alpha)
    canvas.alpha_composite(outline)
    canvas.alpha_composite(art, (1, 1))
    return canvas


def at_size(square, size):
    image = square.resize((size, size), Image.LANCZOS)
    if size <= 64:
        alpha = image.getchannel("A")
        image = image.filter(ImageFilter.UnsharpMask(radius=0.6, percent=40, threshold=2))
        image.putalpha(alpha)
    return image


for source, target in (("logo_dark.png", "app.ico"), ("logo_light.png", "app_light.ico")):
    path = os.path.join(here, source)
    if not os.path.exists(path):
        sys.exit(f"Missing {source}. Put it in this folder and try again.")
    square = rounded_logo(path)
    cutout = cut_out(path)
    frames = [small_icon(cutout, s) if s <= 32 else at_size(square, s) for s in SIZES]
    frames[-1].save(os.path.join(here, target), sizes=[(s, s) for s in SIZES], append_images=frames[:-1])
    print("Created", target, "from", source)
