#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple
from tqdm import tqdm


@dataclass(frozen=True)
class ResourceLocation:
    namespace: str
    path: str

    @classmethod
    def parse(cls, value: str, default_namespace: str = "minecraft") -> "ResourceLocation":
        if ":" in value:
            namespace, path = value.split(":", 1)
            return cls(namespace=namespace, path=path)
        return cls(namespace=default_namespace, path=value)

    def model_file(self, assets_dir: Path) -> Path:
        return assets_dir / self.namespace / "models" / f"{self.path}.json"

    def texture_file(self, assets_dir: Path) -> Path:
        return assets_dir / self.namespace / "textures" / f"{self.path}.png"


def load_json(path: Path) -> Optional[dict]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def collect_textures_from_model(
    model_location: ResourceLocation,
    assets_dir: Path,
    seen_models: Set[ResourceLocation],
    texture_refs: Set[ResourceLocation],
) -> None:
    if model_location in seen_models:
        return
    seen_models.add(model_location)

    model_path = model_location.model_file(assets_dir)
    model_data = load_json(model_path)
    if not model_data:
        return

    textures = model_data.get("textures", {})
    if isinstance(textures, dict):
        for value in textures.values():
            if not isinstance(value, str):
                continue
            if value.startswith("#"):
                continue
            texture_refs.add(ResourceLocation.parse(value, default_namespace=model_location.namespace))

    parent = model_data.get("parent")
    if isinstance(parent, str):
        collect_textures_from_model(
            ResourceLocation.parse(parent, default_namespace=model_location.namespace),
            assets_dir,
            seen_models,
            texture_refs,
        )

    overrides = model_data.get("overrides", [])
    if isinstance(overrides, list):
        for override in overrides:
            if not isinstance(override, dict):
                continue
            override_model = override.get("model")
            if isinstance(override_model, str):
                collect_textures_from_model(
                    ResourceLocation.parse(override_model, default_namespace=model_location.namespace),
                    assets_dir,
                    seen_models,
                    texture_refs,
                )


def unique_name(base_name: str, used_names: Set[str]) -> str:
    candidate = base_name
    index = 2
    while candidate in used_names:
        candidate = f"{base_name}_{index}"
        index += 1
    used_names.add(candidate)
    return candidate


def copy_item_textures(pack_root: Path, output_dir: Path) -> Tuple[int, int, int]:
    assets_dir = pack_root / "assets"
    item_models_dir = assets_dir / "firmskyblock" / "models" / "item"

    if not item_models_dir.is_dir():
        raise FileNotFoundError(f"Item model directory not found: {item_models_dir}")

    output_dir.mkdir(parents=True, exist_ok=True)

    total_items = 0
    copied_textures = 0
    missing_textures = 0

    manifest: Dict[str, List[str]] = {}
    used_output_names: Set[str] = set()

    model_files = sorted(item_models_dir.rglob("*.json"))

    for model_file in tqdm(model_files, desc="Extracting item textures", unit="model"):
        total_items += 1
        relative_model_path = model_file.relative_to(item_models_dir).with_suffix("")
        item_id = "_".join(part.upper() for part in relative_model_path.parts)

        model_location = ResourceLocation(
            namespace="firmskyblock", path=f"item/{relative_model_path.as_posix()}"
        )
        texture_refs: Set[ResourceLocation] = set()
        collect_textures_from_model(model_location, assets_dir, set(), texture_refs)

        sorted_texture_refs = sorted(texture_refs, key=lambda ref: (ref.namespace, ref.path))
        if not sorted_texture_refs:
            manifest[item_id] = []
            continue

        item_outputs: List[str] = []
        if len(sorted_texture_refs) == 1:
            ref = sorted_texture_refs[0]
            source = ref.texture_file(assets_dir)
            destination_name = unique_name(item_id, used_output_names)
            destination = output_dir / f"{destination_name}.png"
            if source.is_file():
                shutil.copy2(source, destination)
                copied_textures += 1
                item_outputs.append(destination.name)
            else:
                missing_textures += 1
        else:
            for ref in sorted_texture_refs:
                source = ref.texture_file(assets_dir)
                suffix = ref.path.split("/")[-1].upper()
                destination_name = unique_name(f"{item_id}__{suffix}", used_output_names)
                destination = output_dir / f"{destination_name}.png"
                if source.is_file():
                    shutil.copy2(source, destination)
                    copied_textures += 1
                    item_outputs.append(destination.name)
                else:
                    missing_textures += 1

        manifest[item_id] = item_outputs

    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")

    return total_items, copied_textures, missing_textures


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract FurfSky Reborn item textures and rename them by SkyBlock item ID."
    )
    parser.add_argument(
        "pack_root",
        nargs="?",
        default="Furfsky-Reborn",
        help="Path to the FurfSky Reborn pack root (default: Furfsky-Reborn)",
    )
    parser.add_argument(
        "--output",
        default="extracted_item_textures",
        help="Output directory for renamed item textures (default: extracted_item_textures)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    pack_root = Path(args.pack_root).resolve()
    output_dir = Path(args.output).resolve()

    try:
        total_items, copied_textures, missing_textures = copy_item_textures(pack_root, output_dir)
    except FileNotFoundError as exc:
        print(f"Error: {exc}")
        return 1

    print(f"Processed item models: {total_items}")
    print(f"Copied textures: {copied_textures}")
    print(f"Missing texture files: {missing_textures}")
    print(f"Output folder: {output_dir}")
    print(f"Manifest: {output_dir / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
