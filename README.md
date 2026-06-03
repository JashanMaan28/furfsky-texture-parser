# SkyTools Texture Pipeline (FurfSky Reborn → CDN)

Extracts SkyBlock item textures from the **FurfSky-Reborn** pack and uploads them
to the SkyTools texture CDN (`cdn.skytools.app/items`, R2 bucket
`skytools-textures`), keyed by SkyBlock item ID (`<ITEM_ID>.png`).

FurfSky-Reborn now ships in the **Catharsis** format (a `pack.cats` blob, usually
inside a `*.cats.zip`), so the pipeline unpacks that container, maps each
`assets/skyblock/items/<id>.json` through its model tree to a texture, fills any
gaps from NEU + vanilla, and uploads only the objects missing from R2.

## Quick start (one command)

```bash
python -m pip install -r requirements.txt

# R2 S3 token (never hardcode):
export R2_ACCESS_KEY_ID=...   R2_SECRET_ACCESS_KEY=...

# Drop the latest FurfSky pack in and run:
python sync.py --input "FurfSky Reborn.cats.zip"
```

`sync.py` chains: unpack → extract → NEU fallback → merge → upload. Flags:
`--input <pack.cats | *.cats.zip | unpacked dir>`, `--skip-neu`, `--no-upload`.

## Uploading images — step by step

1. **Install dependencies** (once):
   ```bash
   python -m pip install -r requirements.txt
   ```

2. **Get an R2 S3 API token.** In the Cloudflare dashboard go to
   **R2 → Manage R2 API Tokens → Create API token** with **Object Read & Write**
   on the `skytools-textures` bucket. Copy the **Access Key ID** and
   **Secret Access Key**, then export them (never commit these):
   ```bash
   export R2_ACCESS_KEY_ID=<access-key-id>
   export R2_SECRET_ACCESS_KEY=<secret-access-key>
   # R2_ACCOUNT_ID defaults to the SkyTools account; override only if needed.
   ```

3. **Drop in the latest FurfSky-Reborn pack** — the `*.cats.zip` (or `pack.cats`)
   download — into this folder. Keep the filename, e.g. `FurfSky Reborn.cats.zip`.

4. **(Optional, for full coverage)** make sure the fallback inputs are present so
   items FurfSky doesn't cover still get textures (see *Fallback inputs* below):
   ```bash
   git clone --depth 1 https://github.com/NotEnoughUpdates/NotEnoughUpdates-REPO.git NEU-REPO
   # and ensure minecraft-1.8.9.jar is in this folder
   ```
   Skip this only if you intend to run with `--skip-neu`.

5. **Build the textures locally (no upload yet):**
   ```bash
   python sync.py --input "FurfSky Reborn.cats.zip" --no-upload
   ```
   This produces `full_item_textures/` (FurfSky + fallback merged).

6. **Audit before uploading** — see what would change on the CDN:
   ```bash
   python upload_s3.py --dry-run
   ```
   Read the counts: `missing` (new), `changed` (CDN art is outdated),
   `identical` (already current), `bucket-only` (stale/orphaned keys).

7. **Upload.** Default mode pushes **missing + changed** (refreshes outdated art):
   ```bash
   python upload_s3.py            # --mode sync (default)
   # python upload_s3.py --mode all          # force re-upload everything
   # python upload_s3.py --delete-orphans    # also remove bucket-only keys
   ```
   > Run `--delete-orphans` only after a **full** build (without `--skip-neu`),
   > otherwise NEU-covered textures will look orphaned and get deleted.

8. **Verify** a couple of items are live (replace the id):
   ```bash
   curl -I https://cdn.skytools.app/items/HYPERION.png   # expect HTTP 200
   ```

**One-shot equivalent** (build + audit-less upload of missing + changed):
```bash
python sync.py --input "FurfSky Reborn.cats.zip"
```
When FurfSky updates, repeat from step 3 with the new pack.

## Scripts

| Script | Purpose |
| --- | --- |
| `sync.py` | One-command orchestrator for the whole pipeline. |
| `unpack_cats.py` | Decode a Catharsis `pack.cats` into a normal file tree. |
| `extract_catharsis.py` | Map `assets/skyblock/items/*.json` → models → `<ITEM_ID>.png`. |
| `extract_neu_fallback.py` | Fill gaps from NEU-REPO + the vanilla 1.8.9 jar. |
| `build_full.py` | Merge extracted + fallback into `full_item_textures/`. |
| `upload_s3.py` | Upload only the missing textures to R2 (env-based creds). |

## Fallback inputs (for `extract_neu_fallback.py`)

- `NEU-REPO/` — clone of `NotEnoughUpdates/NotEnoughUpdates-REPO`
  (`git clone --depth 1 https://github.com/NotEnoughUpdates/NotEnoughUpdates-REPO.git NEU-REPO`).
- `minecraft-1.8.9.jar` — vanilla client jar (for vanilla item/block textures).

Both are optional: `sync.py` runs the fallback best-effort and continues without
it (or pass `--skip-neu`). Generated dirs (`unpacked_pack/`, `extracted_item_textures/`,
`neu_fallback_textures/`, `full_item_textures/`) and pack inputs are git-ignored.

## Notes

- The `.cats` binary format: `CATS` magic + version byte, a big-endian directory
  tree, then a data section of (optionally GZIP'd) file blobs at tree-relative
  offsets. See `unpack_cats.py`.
- Items FurfSky doesn't retexture won't have a CDN texture; the app falls back to
  a rarity-tinted initials tile.
