# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes splash.png: the window shown while the program unpacks and loads (logo, name, 'Wait a second')."""
import os
import sys
from PIL import Image, ImageDraw, ImageFont

here = os.path.dirname(os.path.abspath(__file__))
W, H = 520, 250
NAVY, GREY, BORDER = (23, 32, 56), (92, 102, 122), (190, 196, 208)


def font(size, bold):
    candidates = [r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
                  "/usr/share/fonts/truetype/google-fonts/ofl/opensans/OpenSans[wdth,wght].ttf",
                  "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for path in candidates:
        if os.path.exists(path):
            f = ImageFont.truetype(path, size)
            try:
                f.set_variation_by_axes([700 if bold else 400, 100])
            except Exception:
                pass
            return f
    return ImageFont.load_default()


logo = Image.open(os.path.join(here, "logo_light.png")).convert("RGB")
logo = logo.resize((190, 190), Image.LANCZOS)
card = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(card)
d.rectangle((0, 0, W - 1, H - 1), outline=BORDER, width=2)
card.paste(logo, (22, 18))
d.text((222, 62), "Word", font=font(58, True), fill=NAVY)
d.text((222, 118), "Blind", font=font(58, True), fill=NAVY)
d.text((26, 206), "Wait a second…   \u00b7   Vent et øjeblik…", font=font(19, False), fill=GREY)
card.save(os.path.join(here, "splash.png"))
print("splash.png made")
