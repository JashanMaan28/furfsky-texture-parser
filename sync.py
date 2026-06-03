#!/usr/bin/env python3
"""One-command FurfSky (Catharsis) -> CDN texture sync (semi-automated).

FurfSky-Reborn now ships in the Catharsis format (a `pack.cats` blob, usually
inside a `*.cats.zip`). Drop that file in and run this; it chains:

  1. unpack_cats.py        pack.cats / *.cats.zip -> unpacked_pack/
  2. extract_catharsis.py  unpacked_pack          -> extracted_item_textures/
  3. extract_neu_fallback  (best-effort)          -> neu_fallback_textures/
  4. build_full.py         merge                  -> full_item_textures/
  5. upload_s3.py          upload MISSING          -> r2://skytools-textures

R2 credentials for step 5 come from the environment:
  export R2_ACCESS_KEY_ID=...  R2_SECRET_ACCESS_KEY=...

Examples:
  python sync.py --input "FurfSky Reborn.cats.zip"
  python sync.py --input pack.cats
  python sync.py --input unpacked_pack       # already-unpacked dir
  python sync.py --input pack.cats --skip-neu --no-upload
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
UNPACKED = HERE / "unpacked_pack"


def run_step(label: str, script: str, *args: str, optional: bool = False) -> bool:
    cmd = [sys.executable, str(HERE / script), *args]
    print(f"\n=== {label} ===\n$ {' '.join(cmd)}", flush=True)
    code = subprocess.call(cmd, cwd=HERE)
    if code == 0:
        return True
    if optional:
        print(f"  ! {label} failed (exit {code}) — continuing without it.")
        return False
    print(f"  x {label} failed (exit {code}). Aborting.")
    raise SystemExit(code)


def autodetect() -> Path | None:
    for cand in ("pack.cats", *sorted(str(p) for p in HERE.glob("*.cats.zip"))):
        p = HERE / cand if not Path(cand).is_absolute() else Path(cand)
        if p.exists():
            return p
    return None


def cats_from_zip(zip_path: Path) -> Path:
    """Extract pack.cats out of a *.cats.zip into a temp file."""
    with zipfile.ZipFile(zip_path) as z:
        member = next((n for n in z.namelist() if n.endswith("pack.cats")), None)
        if not member:
            print(f"x No pack.cats found inside {zip_path}", file=sys.stderr)
            raise SystemExit(2)
        tmp = Path(tempfile.mkdtemp()) / "pack.cats"
        tmp.write_bytes(z.read(member))
        return tmp


def resolve_to_unpacked(inp: Path) -> Path:
    """Return a directory containing the unpacked pack (assets/skyblock/items/...)."""
    if inp.is_dir():
        if list(inp.rglob("assets/skyblock/items")):
            return inp
        print(f"x '{inp}' is a dir but has no assets/skyblock/items — not an unpacked Catharsis pack.", file=sys.stderr)
        raise SystemExit(2)

    cats = cats_from_zip(inp) if inp.suffix == ".zip" else inp
    run_step("1/5 Unpack pack.cats", "unpack_cats.py", str(cats), "--output", str(UNPACKED))
    return UNPACKED


def main() -> int:
    ap = argparse.ArgumentParser(description="FurfSky (Catharsis) -> CDN texture sync")
    ap.add_argument("--input", help="pack.cats, a *.cats.zip, or an unpacked dir (auto-detected if omitted)")
    ap.add_argument("--skip-neu", action="store_true", help="skip the NEU/vanilla fallback step")
    ap.add_argument("--no-upload", action="store_true", help="build textures but do not upload to R2")
    args = ap.parse_args()

    inp = Path(args.input) if args.input else autodetect()
    if not inp or not inp.exists():
        print(
            "x No input found. Pass --input <pack.cats | *.cats.zip | unpacked dir>, "
            "or drop pack.cats / *.cats.zip next to this script.",
            file=sys.stderr,
        )
        return 2

    if not args.no_upload and not (
        os.environ.get("R2_ACCESS_KEY_ID") and os.environ.get("R2_SECRET_ACCESS_KEY")
    ):
        print(
            "x Missing R2 credentials. Set R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY, "
            "or run with --no-upload.",
            file=sys.stderr,
        )
        return 2

    unpacked = resolve_to_unpacked(inp)

    run_step("2/5 Extract Catharsis textures", "extract_catharsis.py", str(unpacked))

    if args.skip_neu:
        print("\n=== 3/5 NEU fallback — skipped (--skip-neu) ===")
    else:
        run_step("3/5 NEU + vanilla fallback", "extract_neu_fallback.py", optional=True)

    run_step("4/5 Merge -> full_item_textures", "build_full.py")

    if args.no_upload:
        print("\n=== 5/5 Upload — skipped (--no-upload) ===")
        print("\nDone. Built full_item_textures/ (not uploaded).")
        return 0

    run_step("5/5 Upload missing + changed to R2", "upload_s3.py")
    print("\nDone. FurfSky textures synced to the CDN.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
