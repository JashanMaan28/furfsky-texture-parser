#!/usr/bin/env python3
"""Assemble full_item_textures/ for upload.

Merges the FurfSky extraction (extracted_item_textures/) with the NEU
fallbacks (neu_fallback_textures/). FurfSky textures take precedence, so
they are copied last and overwrite any same-named fallback.

Usage: python build_full.py
"""
from __future__ import annotations

import shutil
from pathlib import Path

FULL = Path("full_item_textures")
# Order matters: NEU fallbacks first, FurfSky last (FurfSky wins on collisions).
SOURCES = [Path("neu_fallback_textures"), Path("extracted_item_textures")]


def main() -> int:
    FULL.mkdir(parents=True, exist_ok=True)

    copied = 0
    for src in SOURCES:
        if not src.exists():
            print(f"  (skip: {src}/ not present)")
            continue
        for png in src.glob("*.png"):
            shutil.copy2(png, FULL / png.name)
            copied += 1

    total = len(list(FULL.glob("*.png")))
    print(f"Merged {copied} file(s) into {FULL}/ — {total} total textures.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
