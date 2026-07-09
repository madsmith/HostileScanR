#!/usr/bin/env python3
"""Publish a model artifact into a model repo and update its manifest.

Copies the given model file into the repo at

    <repo>/<type>/<version>/<sha512>/<name>

and updates <repo>/manifest.json accordingly (creating it if absent). By default
the published version is made the "current" version for its type.

Usage:
    python scripts/publish_model.py <type> <version> <file> [options]

Examples:
    python scripts/publish_model.py scanner 1.0.0 ~/scanner.pt
    python scripts/publish_model.py digit_reader 1.1.0 ./digit_reader.pt --repo ./build/model_repo
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_REPO = Path("build/model_repo")
DEFAULT_BASE_URL = "https://hostiletarget.bitforged.com/models/"
DEFAULT_MIN_APP_VERSION = "0.1.0"
MANIFEST_VERSION = 1

# Known model formats by type; use --format for any other type.
KNOWN_FORMATS = {
    "scanner": "ultralytics-yolo-obb",
    "digit_reader": "crnn-pt",
}

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schemas" / "manifest.schema.json"


def sha512_of(path: Path) -> str:
    digest = hashlib.sha512()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_manifest(path: Path, base_url: str) -> dict:
    if path.exists():
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    return {
        "manifest_version": MANIFEST_VERSION,
        "generated_at": utc_now_iso(),
        "base_url": base_url,
        "models": {},
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Publish a model artifact and update the model manifest.",
    )
    parser.add_argument("type", help="Model type, e.g. 'scanner' or 'digit_reader'.")
    parser.add_argument("version", help="Model version, e.g. '1.0.0'.")
    parser.add_argument("file", type=Path, help="Path to the model file to publish.")
    parser.add_argument(
        "--repo",
        type=Path,
        default=DEFAULT_REPO,
        help=f"Model repo directory (default: {DEFAULT_REPO}).",
    )
    parser.add_argument(
        "--name",
        default=None,
        help="Published file name (default: the source file's name).",
    )
    parser.add_argument(
        "--format",
        dest="fmt",
        default=None,
        help="Model format identifier (default: inferred from type).",
    )
    parser.add_argument(
        "--min-app-version",
        default=DEFAULT_MIN_APP_VERSION,
        help=f"Minimum compatible app version (default: {DEFAULT_MIN_APP_VERSION}).",
    )
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help="base_url to use when creating a new manifest.",
    )
    parser.add_argument(
        "--no-current",
        action="store_true",
        help="Add to history without making this version current.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    src: Path = args.file
    if not src.is_file():
        print(f"error: file not found: {src}", file=sys.stderr)
        return 1

    fmt = args.fmt or KNOWN_FORMATS.get(args.type)
    if not fmt:
        print(
            f"error: no known format for type '{args.type}'; pass --format",
            file=sys.stderr,
        )
        return 1

    name = args.name or src.name
    digest = sha512_of(src)
    size = src.stat().st_size
    rel_path = f"{args.type}/{args.version}/{digest}/{name}"

    repo: Path = args.repo
    dest = repo / rel_path
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)

    # Verify the copy landed intact.
    if sha512_of(dest) != digest:
        print(f"error: copy verification failed for {dest}", file=sys.stderr)
        return 1

    manifest_path = repo / "manifest.json"
    manifest = load_manifest(manifest_path, args.base_url)
    manifest.setdefault("manifest_version", MANIFEST_VERSION)
    manifest.setdefault("base_url", args.base_url)
    manifest["generated_at"] = utc_now_iso()
    models = manifest.setdefault("models", {})

    entry = {
        "version": args.version,
        "path": rel_path,
        "sha512": digest,
        "size_bytes": size,
        "format": fmt,
        "min_app_version": args.min_app_version,
        "released_at": utc_now_iso(),
    }

    model = models.setdefault(args.type, {"current": args.version, "versions": []})
    # Replace any existing entry for this version, then prepend (newest first).
    model["versions"] = [v for v in model["versions"] if v.get("version") != args.version]
    model["versions"].insert(0, entry)
    if not args.no_current:
        model["current"] = args.version
    elif "current" not in model:
        # A type must always have a current version.
        model["current"] = args.version

    with manifest_path.open("w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2)
        handle.write("\n")

    _maybe_validate(manifest)

    base = manifest["base_url"].rstrip("/")
    print(f"Published {args.type} {args.version}" + ("" if not args.no_current else " (not current)"))
    print(f"  file:     {dest}")
    print(f"  sha512:   {digest}")
    print(f"  size:     {size} bytes")
    print(f"  url:      {base}/{rel_path}")
    print(f"  manifest: {manifest_path}")
    return 0


def _maybe_validate(manifest: dict) -> None:
    """Validate the manifest against the schema if jsonschema is available."""
    try:
        import jsonschema  # type: ignore
    except ImportError:
        return
    if not SCHEMA_PATH.exists():
        return
    with SCHEMA_PATH.open("r", encoding="utf-8") as handle:
        schema = json.load(handle)
    try:
        jsonschema.validate(manifest, schema)
    except jsonschema.ValidationError as exc:
        print(f"warning: manifest failed schema validation: {exc.message}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
