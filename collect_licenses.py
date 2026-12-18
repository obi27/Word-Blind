# Copyright (C) 2026 the Word Blind authors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Copies the licence texts of every installed package into the folder third_party_licenses.

The build scripts run this just before building, so the finished program contains the licence
text of each library it bundles (most licences require this). It reads only the packages installed in
the private build environment."""
import importlib.metadata as md
import os
import re
import shutil
import sys

here = os.path.dirname(os.path.abspath(__file__))
out_dir = os.path.join(here, "third_party_licenses")
SKIP = {"pip", "setuptools", "wheel", "pyinstaller", "pyinstaller-hooks-contrib", "altgraph", "pefile",
        "pywin32-ctypes", "macholib"}  # build tools that are not part of the finished program
LICENCE_FILE = re.compile(r"(licen[sc]e|copying|notice|authors|copyright)", re.IGNORECASE)

if os.path.isdir(out_dir):
    shutil.rmtree(out_dir)
os.makedirs(out_dir)

index = ["# Licences of bundled libraries", "",
         "Each folder holds the licence files that came with that package.", ""]
count = 0
for dist in sorted(md.distributions(), key=lambda d: (d.metadata["Name"] or "").lower()):
    name = dist.metadata["Name"] or ""
    if not name or name.lower().replace("_", "-") in SKIP:
        continue
    version = dist.version or ""
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", f"{name}-{version}")
    copied = []
    for item in dist.files or []:
        base = os.path.basename(str(item))
        if not LICENCE_FILE.search(base) or base.lower().endswith((".py", ".pyc", ".so", ".pyd")):
            continue
        try:
            source = dist.locate_file(item)
            if not os.path.isfile(source):
                continue
            target_dir = os.path.join(out_dir, safe)
            os.makedirs(target_dir, exist_ok=True)
            target = os.path.join(target_dir, base)
            n = 1
            while os.path.exists(target):
                n += 1
                target = os.path.join(target_dir, f"{n}_{base}")
            shutil.copyfile(source, target)
            copied.append(os.path.basename(target))
        except Exception as error:
            print("Licence note:", name, error)
    declared = dist.metadata.get("License-Expression") or dist.metadata.get("License") or ""
    declared = " ".join(str(declared).split())[:120]
    if not declared:
        classifiers = [c.split("::")[-1].strip() for c in (dist.metadata.get_all("Classifier") or []) if c.startswith("License ::")]
        declared = ", ".join(classifiers)
    index.append(f"- {name} {version}: {declared or 'see the package'}" + ("" if copied else "  (no licence file found in the package)"))
    count += 1

for extra in ("LICENSE.txt", "LICENSE"):
    path = os.path.join(sys.base_prefix, extra)
    if os.path.isfile(path):
        os.makedirs(os.path.join(out_dir, "Python"), exist_ok=True)
        shutil.copyfile(path, os.path.join(out_dir, "Python", "LICENSE.txt"))
        index.append("- Python: PSF licence (Python/LICENSE.txt)")
        break

with open(os.path.join(out_dir, "INDEX.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(index) + "\n")
print(f"Saved licence information for {count} packages to third_party_licenses")
