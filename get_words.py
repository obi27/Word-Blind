# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Downloads COR, the Danish Central Word Register (ordregister.dk), and packs it for the app."""
import gzip
import os
import sys
import urllib.request

here = os.path.dirname(os.path.abspath(__file__))
app = open(os.path.join(here, "dyslexia_assistant.py"), encoding="utf-8").read()
# Reuse the app's own address and packing code, without starting the app
block = app[app.index('COR_URL = "'):app.index("class CorWords:")]
exec(block)



def fetch(url):
    print("Downloading", url)
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read().decode("utf-8")


try:
    core = fetch(COR_URL)
    try:
        extra = fetch(COR_EXT_URL)
    except Exception as error:
        extra = ""
        print(f"NOTE: the extra words (COR.EXT) could not be downloaded: {error}")
    count = pack_cor(core, os.path.join(here, COR_FILE), extra_text=extra)
    added = count - len(cor_rows(core))
    print(f"Saved {count} Danish word entries to {COR_FILE} ({added} of them from COR.EXT)")
    if extra and not added:
        print("NOTE: COR.EXT was downloaded but added nothing. Its format may have changed.")
except Exception as error:
    sys.exit(f"Could not get the Danish word list: {error}")
