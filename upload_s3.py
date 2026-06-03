#!/usr/bin/env python3
"""Audit + upload textures to R2 (S3-compatible API).

Compares local full_item_textures/ against the R2 bucket by content hash
(R2 ETag == MD5 for our small single-part PNGs) and classifies every file as:

  missing     - local file not in the bucket
  changed     - in the bucket but the bytes differ (e.g. old FurfSky art)
  identical   - same bytes already on the CDN
  bucket-only - in the bucket but no longer produced locally (orphaned/stale)

Modes:
  --dry-run            audit only, upload nothing  (answers "is the CDN current?")
  --mode missing       upload only missing files
  --mode sync          upload missing + changed    (default — keeps CDN current)
  --mode all           re-upload everything
  --delete-orphans     also delete bucket-only keys (use with care)

Credentials come from the environment:
  export R2_ACCESS_KEY_ID=...  R2_SECRET_ACCESS_KEY=...  [R2_ACCOUNT_ID=...]
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

ACCOUNT_ID = os.environ.get("R2_ACCOUNT_ID", "6f4c40936f980b563cf34b7fc02614c1")
ENDPOINT = f"https://{ACCOUNT_ID}.r2.cloudflarestorage.com"
BUCKET = os.environ.get("R2_BUCKET", "skytools-textures")
SOURCE_DIR = Path(os.environ.get("SOURCE_DIR", "full_item_textures"))
ACCESS_KEY = os.environ.get("R2_ACCESS_KEY_ID")
SECRET_KEY = os.environ.get("R2_SECRET_ACCESS_KEY")


def md5_hex(path: Path) -> str:
    h = hashlib.md5()
    h.update(path.read_bytes())
    return h.hexdigest()


def list_bucket(s3) -> dict[str, str]:
    """Return {key: etag_md5}. Multipart ETags (containing '-') are returned as-is."""
    out: dict[str, str] = {}
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET):
        for obj in page.get("Contents", []):
            out[obj["Key"]] = obj["ETag"].strip('"')
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Audit/upload textures to R2")
    ap.add_argument("--mode", choices=["missing", "sync", "all"], default="sync")
    ap.add_argument("--dry-run", action="store_true", help="audit only, do not upload")
    ap.add_argument("--delete-orphans", action="store_true", help="delete bucket-only keys")
    args = ap.parse_args()

    if not ACCESS_KEY or not SECRET_KEY:
        print("ERROR: set R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY.", file=sys.stderr)
        return 2
    if not SOURCE_DIR.is_dir():
        print(f"ERROR: {SOURCE_DIR}/ not found — run the pipeline first.", file=sys.stderr)
        return 2

    import boto3  # lazy import so --help works without the dependency installed

    s3 = boto3.client(
        "s3", endpoint_url=ENDPOINT,
        aws_access_key_id=ACCESS_KEY, aws_secret_access_key=SECRET_KEY,
        region_name="auto",
    )

    local = {f.name: f for f in sorted(SOURCE_DIR.glob("*.png"))}
    print(f"Local: {len(local)} files. Listing bucket r2://{BUCKET}/ ...")
    remote = list_bucket(s3)
    print(f"Bucket: {len(remote)} objects.\n")

    missing, changed, identical = [], [], []
    for name, path in local.items():
        etag = remote.get(name)
        if etag is None:
            missing.append(name)
        elif "-" in etag or etag != md5_hex(path):  # multipart or differing bytes
            changed.append(name)
        else:
            identical.append(name)
    bucket_only = sorted(set(remote) - set(local))

    print("=== AUDIT ===")
    print(f"  identical   : {len(identical)}")
    print(f"  changed     : {len(changed)}   (old CDN art differs from new extraction)")
    print(f"  missing     : {len(missing)}")
    print(f"  bucket-only : {len(bucket_only)} (orphaned / no longer produced)")
    for label, items in (("changed", changed), ("missing", missing), ("bucket-only", bucket_only)):
        if items:
            print(f"  e.g. {label}: " + ", ".join(items[:8]) + (" ..." if len(items) > 8 else ""))

    if args.dry_run:
        print("\n(dry run — nothing uploaded)")
        return 0

    to_upload = {
        "missing": missing,
        "sync": missing + changed,
        "all": list(local.keys()),
    }[args.mode]
    print(f"\nUploading {len(to_upload)} file(s) (mode={args.mode})...")

    ok = fail = 0
    for i, key in enumerate(to_upload, 1):
        try:
            s3.upload_file(str(local[key]), BUCKET, key, ExtraArgs={"ContentType": "image/png"})
            ok += 1
        except Exception as e:
            fail += 1
            print(f"\n  FAIL {key}: {e}", flush=True)
        print(f"\r  {i}/{len(to_upload)} — {ok} ok, {fail} fail", end="", flush=True)
    print()

    if args.delete_orphans and bucket_only:
        print(f"\nDeleting {len(bucket_only)} orphaned object(s)...")
        for i in range(0, len(bucket_only), 1000):
            batch = [{"Key": k} for k in bucket_only[i : i + 1000]]
            s3.delete_objects(Bucket=BUCKET, Delete={"Objects": batch})
        print("  orphans deleted.")

    print(f"\nDone. Uploaded {ok}, failed {fail}.")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
