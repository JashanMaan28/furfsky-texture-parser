# Minecraft Texture Parser (FurfSky Reborn)

Extracts item textures from the FurfSky Reborn resource pack and exports them renamed by SkyBlock-style item ID.

## Features

- Parses all item model JSON files under `assets/firmskyblock/models/item`
- Resolves parent model chains and model overrides recursively
- Finds all linked PNG textures across namespaces
- Exports textures with item-ID-based names
- Generates a `manifest.json` mapping each item ID to output files
- Displays a CLI progress bar during extraction

## Requirements

- Python 3.10+
- Windows PowerShell (examples below), though script is cross-platform

## Quick Start

```powershell
# From repository root
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python .\extract_textures_by_item_id.py
```

## Usage

```powershell
python .\extract_textures_by_item_id.py [pack_root] [--output OUTPUT_DIR]
```

### Arguments

- `pack_root` (optional): Path to resource pack root. Defaults to `Furfsky-Reborn`
- `--output` (optional): Output folder path. Defaults to `extracted_item_textures`

### Examples

```powershell
# Default input/output
python .\extract_textures_by_item_id.py

# Custom pack location
python .\extract_textures_by_item_id.py "E:\packs\Furfsky-Reborn"

# Custom output folder
python .\extract_textures_by_item_id.py --output .\out\textures
```

## Output

The output directory contains:

- Renamed PNG files such as:
  - `ABSOLUTE_ENDER_PEARL.png`
  - `ADAPTIVE_BOOTS__BERSERKER_ADAPTIVE_BOOTS.png` (when multiple textures are linked)
- `manifest.json` containing:
  - key: item ID
  - value: list of generated texture files

## Project Structure

```text
.
├── extract_textures_by_item_id.py
├── requirements.txt
└── README.md
```

## Notes

- Item IDs are derived from the item model path/name and normalized to uppercase with underscores.
- The script avoids filename collisions by appending numeric suffixes when needed.
- Generated outputs are ignored by git via `.gitignore`.

## Contributing

Issues and pull requests are welcome. Keep changes focused and include a short description of behavior changes.
