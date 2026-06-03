#!/usr/bin/env python3
"""
Extract item textures for NEU items not covered by FurfSky Reborn.

For skull/head items: downloads rendered heads from mc-heads.net.
For vanilla items: maps itemid+damage to 1.8.9 textures from the client jar.
"""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import time
import zipfile
from pathlib import Path
from typing import Dict, Optional, Set
from urllib.error import HTTPError
from urllib.request import urlopen, urlretrieve

from PIL import Image
from tqdm import tqdm

NEU_REPO = Path("NEU-REPO/items")
FURFSKY_MANIFEST = Path("extracted_item_textures/manifest.json")
VANILLA_JAR = Path("minecraft-1.8.9.jar")
OUTPUT_DIR = Path("neu_fallback_textures")

# ── Vanilla itemid → texture filename mapping ──────────────────────────
# For items whose texture filename differs from their itemid
ITEM_TEXTURE_MAP: Dict[str, str] = {
    "beef": "beef_raw",
    "chicken": "chicken_raw",
    "porkchop": "porkchop_raw",
    "mutton": "mutton_raw",
    "rabbit": "rabbit_raw",
    "baked_potato": "potato_baked",
    "book": "book_normal",
    "bow": "bow_standby",
    "bucket": "bucket_empty",
    "water_bucket": "bucket_water",
    "lava_bucket": "bucket_lava",
    "milk_bucket": "bucket_milk",
    "cooked_beef": "beef_cooked",
    "cooked_chicken": "chicken_cooked",
    "cooked_porkchop": "porkchop_cooked",
    "cooked_mutton": "mutton_cooked",
    "cooked_rabbit": "rabbit_cooked",
    "golden_apple": "apple_golden",
    "filled_map": "map_filled",
    "map": "map_empty",
    "chest_minecart": "minecart_chest",
    "command_block_minecart": "minecart_command_block",
    "furnace_minecart": "minecart_furnace",
    "hopper_minecart": "minecart_hopper",
    "tnt_minecart": "minecart_tnt",
    "writable_book": "book_writable",
    "written_book": "book_written",
    "enchanted_book": "book_enchanted",
    "fishing_rod": "fishing_rod_uncast",
    "fireworks": "fireworks",
    "firework_charge": "fireworks_charge",
    "nether_star": "nether_star",
    "banner": "banner_base",
    "sign": "sign",
    "wooden_door": "door_wood",
    "iron_door": "door_iron",
    "acacia_door": "door_acacia",
    "birch_door": "door_birch",
    "dark_oak_door": "door_dark_oak",
    "jungle_door": "door_jungle",
    "spruce_door": "door_spruce",
    "armor_stand": "wooden_armorstand",
    "spawn_egg": "spawn_egg",
    "fermented_spider_eye": "spider_eye_fermented",
    "fire_charge": "fireball",
    "glass_bottle": "potion_bottle_empty",
    "potion": "potion_bottle_drinkable",
    "golden_carrot": "carrot_golden",
    "golden_axe": "gold_axe",
    "golden_boots": "gold_boots",
    "golden_chestplate": "gold_chestplate",
    "golden_helmet": "gold_helmet",
    "golden_hoe": "gold_hoe",
    "golden_horse_armor": "gold_horse_armor",
    "golden_leggings": "gold_leggings",
    "golden_pickaxe": "gold_pickaxe",
    "golden_shovel": "gold_shovel",
    "golden_sword": "gold_sword",
    "melon_seeds": "seeds_melon",
    "pumpkin_seeds": "seeds_pumpkin",
    "wheat_seeds": "seeds_wheat",
    "poisonous_potato": "potato_poisonous",
    "minecart": "minecart_normal",
    "redstone": "redstone_dust",
    "slime_ball": "slimeball",
    "speckled_melon": "melon_speckled",
    "skull": "skull_char",
    "wooden_axe": "wood_axe",
    "wooden_hoe": "wood_hoe",
    "wooden_pickaxe": "wood_pickaxe",
    "wooden_shovel": "wood_shovel",
    "wooden_sword": "wood_sword",
    "cooked_fish": "fish_cooked",
    "fish": "fish_raw",
}

# Blocks that should map to specific block texture files
BLOCK_TEXTURE_MAP: Dict[str, str] = {
    "anvil": "anvil_base",
    "cactus": "cactus_side",
    "chest": "planks_oak",
    "ender_chest": "obsidian",
    "crafting_table": "crafting_table_front",
    "furnace": "furnace_front_off",
    "dispenser": "dispenser_front_horizontal",
    "dropper": "dropper_front_horizontal",
    "enchanting_table": "enchanting_table_top",
    "jukebox": "jukebox_top",
    "tnt": "tnt_side",
    "torch": "torch_on",
    "redstone_torch": "redstone_torch_on",
    "redstone_lamp": "redstone_lamp_off",
    "piston": "piston_side",
    "sticky_piston": "piston_top_sticky",
    "daylight_detector": "daylight_detector_top",
    "tripwire_hook": "trip_wire_source",
    "hay_block": "hay_block_side",
    "melon_block": "melon_side",
    "pumpkin": "pumpkin_face_off",
    "lit_pumpkin": "pumpkin_face_on",
    "end_portal_frame": "endframe_top",
    "mycelium": "mycelium_top",
    "grass": "grass_top",
    "packed_ice": "ice_packed",
    "mossy_cobblestone": "cobblestone_mossy",
    "brown_mushroom": "mushroom_brown",
    "red_mushroom": "mushroom_red",
    "brown_mushroom_block": "mushroom_block_skin_brown",
    "red_mushroom_block": "mushroom_block_skin_red",
    "snow_layer": "snow",
    "trapped_chest": "planks_oak",
    "rail": "rail_normal",
    "golden_rail": "rail_golden",
    "activator_rail": "rail_activator",
    "detector_rail": "rail_detector",
    "glass_pane": "glass",
    "cobblestone_wall": "cobblestone",
    "nether_brick_fence": "nether_brick",
    "brick_block": "brick",
    # Stairs/slabs/fences → use their plank/block texture
    "oak_stairs": "planks_oak",
    "spruce_stairs": "planks_spruce",
    "birch_stairs": "planks_birch",
    "jungle_stairs": "planks_jungle",
    "acacia_stairs": "planks_acacia",
    "dark_oak_stairs": "planks_big_oak",
    "stone_stairs": "cobblestone",
    "brick_stairs": "brick",
    "stone_brick_stairs": "stonebrick",
    "nether_brick_stairs": "nether_brick",
    "sandstone_stairs": "sandstone_normal",
    "red_sandstone_stairs": "red_sandstone_normal",
    "quartz_stairs": "quartz_block_side",
    "fence": "planks_oak",
    "spruce_fence": "planks_spruce",
    "birch_fence": "planks_birch",
    "jungle_fence": "planks_jungle",
    "acacia_fence": "planks_acacia",
    "dark_oak_fence": "planks_big_oak",
    "fence_gate": "planks_oak",
    "spruce_fence_gate": "planks_spruce",
    "birch_fence_gate": "planks_birch",
    "jungle_fence_gate": "planks_jungle",
    "acacia_fence_gate": "planks_acacia",
    "dark_oak_fence_gate": "planks_big_oak",
    "stone_button": "stone",
    "wooden_button": "planks_oak",
    "stone_pressure_plate": "stone",
    "wooden_pressure_plate": "planks_oak",
    "light_weighted_pressure_plate": "gold_block",
    "heavy_weighted_pressure_plate": "iron_block",
    "stone_slab": "stone_slab_top",
    "stone_slab2": "red_sandstone_top",
    "wooden_slab": "planks_oak",
    "prismarine": "prismarine_rough",
    "quartz_block": "quartz_block_side",
    "sandstone": "sandstone_normal",
    "red_sandstone": "red_sandstone_normal",
    # Multi-variant blocks (damage=0 default)
    "planks": "planks_oak",
    "log": "log_oak",
    "log2": "log_acacia",
    "leaves": "leaves_oak",
    "leaves2": "leaves_acacia",
    "sapling": "sapling_oak",
    "wool": "wool_colored_white",
    "carpet": "wool_colored_white",
    "stained_glass": "glass",
    "stained_glass_pane": "glass",
    "stained_hardened_clay": "hardened_clay",
    "double_plant": "flower_sunflower_front",
    "red_flower": "flower_rose",
    "yellow_flower": "flower_dandelion",
    "monster_egg": "stone",
}


def extract_skull_texture_hash(nbt_str: str) -> Optional[str]:
    """Extract the texture hash from an NBT SkullOwner string."""
    # Find base64 Value in the NBT string
    match = re.search(r'Value:"([A-Za-z0-9+/=]+)"', nbt_str)
    if not match:
        # Try alternate format without quotes
        match = re.search(r'Value:([A-Za-z0-9+/=]+)', nbt_str)
    if not match:
        return None

    try:
        decoded = base64.b64decode(match.group(1)).decode("utf-8")
        data = json.loads(decoded)
        url = data["textures"]["SKIN"]["url"]
        # Extract hash from URL like http://textures.minecraft.net/texture/abc123...
        return url.rstrip("/").split("/")[-1]
    except Exception:
        return None


def download_head(texture_hash: str, destination: Path) -> bool:
    """Download a rendered head from mc-heads.net."""
    url = f"https://mc-heads.net/head/{texture_hash}/64"
    try:
        urlretrieve(url, str(destination))
        return True
    except (HTTPError, OSError):
        return False


def resolve_vanilla_texture(
    mc_id: str, damage: int, item_textures: Dict[str, str], block_textures: Dict[str, str]
) -> Optional[str]:
    """Resolve a vanilla itemid+damage to a texture path inside the jar."""
    # 1. Direct item texture match
    if mc_id in item_textures:
        return item_textures[mc_id]

    # 2. Known item name mapping
    mapped = ITEM_TEXTURE_MAP.get(mc_id)
    if mapped and mapped in item_textures:
        return item_textures[mapped]

    # 3. Known block mapping
    mapped = BLOCK_TEXTURE_MAP.get(mc_id)
    if mapped and mapped in block_textures:
        return block_textures[mapped]

    # 4. Try block texture with same name
    if mc_id in block_textures:
        return block_textures[mc_id]

    return None


def main() -> int:
    # Load FurfSky manifest to find already-covered items
    manifest = json.loads(FURFSKY_MANIFEST.read_text(encoding="utf-8"))
    furfsky_ids = set(manifest.keys())

    # Load NEU item list
    neu_files = sorted(f for f in os.listdir(NEU_REPO) if f.endswith(".json"))
    all_neu_ids = {f.replace(".json", "") for f in neu_files}
    missing_ids = all_neu_ids - furfsky_ids

    print(f"FurfSky covers: {len(furfsky_ids)}")
    print(f"NEU total: {len(all_neu_ids)}")
    print(f"Missing (to extract): {len(missing_ids)}")

    # Load vanilla textures from jar
    jar = zipfile.ZipFile(str(VANILLA_JAR))
    item_textures = {
        f.split("/")[-1].replace(".png", ""): f
        for f in jar.namelist()
        if f.startswith("assets/minecraft/textures/items/") and f.endswith(".png")
    }
    block_textures = {
        f.split("/")[-1].replace(".png", ""): f
        for f in jar.namelist()
        if f.startswith("assets/minecraft/textures/blocks/") and f.endswith(".png")
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    skulls_ok = 0
    skulls_fail = 0
    vanilla_ok = 0
    vanilla_fail = 0
    failed_items: list[str] = []

    for item_id in tqdm(sorted(missing_ids), desc="Extracting NEU fallbacks", unit="item"):
        item_path = NEU_REPO / f"{item_id}.json"
        if not item_path.exists():
            continue

        data = json.loads(item_path.read_text(encoding="utf-8"))
        nbt = data.get("nbttag", "")
        # NEU ids carry a ";<variant>" suffix (e.g. ATTRIBUTE_SHARD_ALMIGHTY;1);
        # the app/CDN key is the canonical id before the ";". Strip it so the
        # uploaded texture matches the id the frontend requests. Skip if a
        # base-name texture already exists (sorted loop => lowest variant wins).
        base_id = item_id.split(";", 1)[0]
        dest = OUTPUT_DIR / f"{base_id}.png"
        if dest.exists():
            continue

        if "SkullOwner" in nbt:
            texture_hash = extract_skull_texture_hash(nbt)
            if texture_hash and download_head(texture_hash, dest):
                skulls_ok += 1
            else:
                skulls_fail += 1
                failed_items.append(item_id)
        else:
            mc_id = data.get("itemid", "").replace("minecraft:", "")
            damage = data.get("damage", 0)
            jar_path = resolve_vanilla_texture(mc_id, damage, item_textures, block_textures)

            if jar_path:
                with jar.open(jar_path) as src:
                    img = Image.open(src)
                    w, h = img.size
                    # Handle animated block textures
                    if h > w and w > 0 and h % w == 0:
                        img = img.crop((0, 0, w, w))
                    img.save(str(dest))
                vanilla_ok += 1
            else:
                vanilla_fail += 1
                failed_items.append(item_id)

    print(f"\nSkull items downloaded: {skulls_ok}")
    print(f"Skull items failed: {skulls_fail}")
    print(f"Vanilla items extracted: {vanilla_ok}")
    print(f"Vanilla items failed: {vanilla_fail}")
    print(f"Total extracted: {skulls_ok + vanilla_ok}")
    print(f"Total failed: {skulls_fail + vanilla_fail}")
    print(f"Output: {OUTPUT_DIR}")

    if failed_items:
        failed_path = OUTPUT_DIR / "_failed.json"
        failed_path.write_text(json.dumps(sorted(failed_items), indent=2), encoding="utf-8")
        print(f"Failed items list: {failed_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
