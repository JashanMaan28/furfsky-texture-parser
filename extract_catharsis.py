#!/usr/bin/env python3
"""Extract item textures from an unpacked Catharsis (FurfSky-Reborn) pack.

FurfSky migrated to the Catharsis format. Items are keyed by SkyBlock id in
`assets/skyblock/items/<id>.json`, whose Catharsis model-selection tree points
at vanilla-style models (`<ns>:item/<name>`) which resolve to PNG textures
(`<ns>:item/<name>` under `assets/<ns>/textures/`).

Pipeline:  pack.cats --(unpack_cats.py)--> unpacked/ --(this)--> <ITEM_ID>.png

Usage:
  python extract_catharsis.py [unpacked_dir] [--output OUTPUT_DIR]
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path

MODEL_REF = re.compile(r"^[a-z0-9_]+:item/")


def build_index(root: Path) -> tuple[dict[str, Path], dict[str, Path]]:
    """Map `<ns>:item/<name>` -> models json / textures png, across all contexts."""
    models: dict[str, Path] = {}
    textures: dict[str, Path] = {}
    for assets in root.rglob("assets"):
        if not assets.is_dir():
            continue
        for ns_dir in assets.iterdir():
            ns = ns_dir.name
            mdir = ns_dir / "models"
            if mdir.is_dir():
                for f in mdir.rglob("*.json"):
                    rel = f.relative_to(mdir).with_suffix("").as_posix()
                    models.setdefault(f"{ns}:{rel}", f)
            tdir = ns_dir / "textures"
            if tdir.is_dir():
                for f in tdir.rglob("*.png"):
                    rel = f.relative_to(tdir).with_suffix("").as_posix()
                    textures.setdefault(f"{ns}:{rel}", f)
    return models, textures


def collect_model_refs(node: object, out: list[str]) -> None:
    """Walk a Catharsis model-selection tree, collecting `<ns>:item/...` model refs."""
    if isinstance(node, dict):
        m = node.get("model")
        if isinstance(m, str) and MODEL_REF.match(m):
            out.append(m)
        for v in node.values():
            collect_model_refs(v, out)
    elif isinstance(node, list):
        for v in node:
            collect_model_refs(v, out)


def resolve_texture(model_ref: str, models: dict[str, Path], textures: dict[str, Path],
                    seen: set[str] | None = None) -> Path | None:
    """Resolve a model ref to a PNG via its texture layers / parent chain."""
    seen = seen or set()
    if model_ref in seen:
        return None
    seen.add(model_ref)
    mpath = models.get(model_ref)
    if not mpath:
        return None
    try:
        data = json.loads(mpath.read_text(encoding="utf-8"))
    except Exception:
        return None
    tex = data.get("textures") or {}
    for key in ("layer0", "0", "all", "texture"):
        ref = tex.get(key)
        if isinstance(ref, str) and MODEL_REF.match(ref) and ref in textures:
            return textures[ref]
    # any texture layer
    for ref in tex.values():
        if isinstance(ref, str) and ref in textures:
            return textures[ref]
    # follow parent
    parent = data.get("parent")
    if isinstance(parent, str) and MODEL_REF.match(parent):
        return resolve_texture(parent, models, textures, seen)
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="Extract textures from an unpacked Catharsis pack")
    ap.add_argument("unpacked", nargs="?", default="unpacked_pack", help="unpacked pack dir")
    ap.add_argument("--output", default="extracted_item_textures", help="output dir")
    args = ap.parse_args()

    root = Path(args.unpacked)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)

    models, textures = build_index(root)
    item_files = list(root.rglob("assets/skyblock/items/*.json"))
    print(f"Index: {len(models)} models, {len(textures)} textures, {len(item_files)} item mappings")

    manifest: dict[str, str] = {}
    resolved = unresolved = 0
    for f in item_files:
        item_id = f.stem.upper()
        try:
            spec = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            unresolved += 1
            continue
        refs: list[str] = []
        collect_model_refs(spec, refs)
        png = next((p for r in refs if (p := resolve_texture(r, models, textures))), None)
        if png is None:
            unresolved += 1
            continue
        dest = out / f"{item_id}.png"
        shutil.copy2(png, dest)
        manifest[item_id] = dest.name
        resolved += 1

    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Resolved {resolved}/{len(item_files)} items ({unresolved} unresolved) -> {out}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
