#!/usr/bin/env python3
"""Unpack a Catharsis `pack.cats` container into a normal resource-pack tree.

Format: https://catharsis.meowdd.ing/miscellaneous/cats_file_format.html
  Header   : magic Int 0x43415453 ("CATS"), version UByte, root Directory
  Directory: entryCount UShort, entries[]
  Entry    : type UByte (0=file, 1=dir), nameLen UByte, name[nameLen] (ASCII),
             then  file -> { offset Int, size Int, compression UByte }
                   dir  -> Directory
  compression: 0xFF = none, 0xFE = GZIP.
  Integers are big-endian; `offset` is measured from the start of the file.

Usage:
  python unpack_cats.py path/to/pack.cats [--output unpacked_pack]
"""
from __future__ import annotations

import argparse
import gzip
import struct
from pathlib import Path

MAGIC = 0x43415453


class Reader:
    def __init__(self, data: bytes) -> None:
        self.d = data
        self.p = 0

    def u8(self) -> int:
        v = self.d[self.p]
        self.p += 1
        return v

    def u16(self) -> int:
        v = struct.unpack_from(">H", self.d, self.p)[0]
        self.p += 2
        return v

    def i32(self) -> int:
        v = struct.unpack_from(">i", self.d, self.p)[0]
        self.p += 4
        return v

    def name(self, n: int) -> str:
        s = self.d[self.p : self.p + n].decode("ascii", "replace")
        self.p += n
        return s


def main() -> int:
    ap = argparse.ArgumentParser(description="Unpack a Catharsis pack.cats file")
    ap.add_argument("cats", help="path to pack.cats")
    ap.add_argument("--output", default="unpacked_pack", help="output directory")
    args = ap.parse_args()

    data = Path(args.cats).read_bytes()
    r = Reader(data)

    magic = r.i32()
    if magic != MAGIC:
        print(f"Not a CATS file (magic={magic:#010x})")
        return 2
    version = r.u8()

    files: list[tuple[Path, int, int, int]] = []

    def walk(prefix: Path) -> None:
        count = r.u16()
        for _ in range(count):
            etype = r.u8()
            nlen = r.u8()
            nm = r.name(nlen)
            if etype == 1:
                walk(prefix / nm)
            elif etype == 0:
                off = r.i32()
                size = r.i32()
                comp = r.u8()
                files.append((prefix / nm, off, size, comp))
            else:
                raise ValueError(f"unknown entry type {etype} at byte {r.p}")

    walk(Path())
    # File offsets are relative to the data section, which begins immediately
    # after the header + directory tree (i.e. the current reader position).
    data_start = r.p

    out = Path(args.output)
    ok = failed = 0
    for rel, off, size, comp in files:
        start = data_start + off
        blob = data[start : start + size]
        if comp == 0xFE:
            try:
                blob = gzip.decompress(blob)
            except Exception as e:
                failed += 1
                print(f"  gunzip failed for {rel}: {e}")
                continue
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(blob)
        ok += 1

    print(
        f"CATS v{version}: {len(files)} file entries, wrote {ok}, failed {failed} -> {out}/"
    )
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
