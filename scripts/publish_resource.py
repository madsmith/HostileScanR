#!/usr/bin/env python3
"""Publish a resource artifact into the resource repo and update its manifest.

The repo directory is the served resources root. Copies the given resource file
into it at

    <repo>/<kind>/<type>/<version>/<sha512>/<name>

(kind is "models" or "config") and updates <repo>/manifest.json accordingly
(creating it if absent). By default the published version is made the "current"
version for its type.

The special type "version" publishes no artifact: it records the given
application version in the manifest's top-level "app" block, which clients use
to suggest an app update.

Usage:
    python scripts/publish_resource.py <type> <version> [file] [options]

Examples:
    python scripts/publish_resource.py scanner 1.0.0 ~/scanner.pt
    python scripts/publish_resource.py digit_reader 1.1.0 ./digit_reader.pt
    python scripts/publish_resource.py ping_analyzer 2 ./ping_analyzer.yaml
    python scripts/publish_resource.py version 1.0.1
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

# The repo directory is the served resources root (mapped to base_url). The
# manifest lives at <repo>/manifest.json; each artifact goes under its kind
# subdir: <repo>/<kind>/<type>/<version>/<sha512>/<name>.
DEFAULT_REPO = Path("build/resource_repo")
DEFAULT_BASE_URL = "https://hostiletarget.bitforged.com/resources/"
DEFAULT_MIN_APP_VERSION = "0.1.0"
MANIFEST_VERSION = 1

# Known resource formats by type; use --format for any other type.
KNOWN_FORMATS = {
    "scanner": "ultralytics-yolo-obb",
    "digit_reader": "crnn-pt",
    "ping_analyzer": "ping-analyzer-yaml",
}

# Kind subdirectory each type is published under; use --kind for any other type.
KNOWN_KINDS = {
    "scanner": "models",
    "digit_reader": "models",
    "ping_analyzer": "config",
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
        "resources": {},
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Publish a resource artifact and update the resource manifest.",
    )
    parser.add_argument(
        "type",
        help="Resource type, e.g. 'scanner' or 'ping_analyzer'; 'version' publishes the app version.",
    )
    parser.add_argument("version", help="Resource version, e.g. '1.0.0'.")
    parser.add_argument(
        "file",
        type=Path,
        nargs="?",
        default=None,
        help="Path to the resource file to publish (omitted for type 'version').",
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=DEFAULT_REPO,
        help=f"Resource repo directory (default: {DEFAULT_REPO}).",
    )
    parser.add_argument(
        "--kind",
        default=None,
        help="Kind subdirectory: 'models' or 'config' (default: inferred from type).",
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
        help="Resource format identifier (default: inferred from type).",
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

    if args.type == "version":
        return publish_app_version(args)

    src: Path | None = args.file
    if src is None:
        print(f"error: a resource file is required for type '{args.type}'", file=sys.stderr)
        return 1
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

    kind = args.kind or KNOWN_KINDS.get(args.type)
    if not kind:
        print(
            f"error: no known kind for type '{args.type}'; pass --kind",
            file=sys.stderr,
        )
        return 1

    name = args.name or src.name
    digest = sha512_of(src)
    size = src.stat().st_size
    rel_path = f"{kind}/{args.type}/{args.version}/{digest}/{name}"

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
    resources = manifest.setdefault("resources", {})

    entry = {
        "version": args.version,
        "path": rel_path,
        "sha512": digest,
        "size_bytes": size,
        "format": fmt,
        "min_app_version": args.min_app_version,
        "released_at": utc_now_iso(),
    }

    resource = resources.setdefault(args.type, {"current": args.version, "versions": []})
    # Replace any existing entry for this version, then prepend (newest first).
    resource["versions"] = [v for v in resource["versions"] if v.get("version") != args.version]
    resource["versions"].insert(0, entry)
    if not args.no_current:
        resource["current"] = args.version
    elif "current" not in resource:
        # A type must always have a current version.
        resource["current"] = args.version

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


def publish_app_version(args: argparse.Namespace) -> int:
    """Record the application version in the manifest's top-level 'app' block."""
    if args.file is not None:
        print("error: type 'version' takes no file argument", file=sys.stderr)
        return 1

    manifest_path = args.repo / "manifest.json"
    manifest = load_manifest(manifest_path, args.base_url)
    manifest.setdefault("manifest_version", MANIFEST_VERSION)
    manifest.setdefault("base_url", args.base_url)
    manifest["generated_at"] = utc_now_iso()
    manifest["app"] = {"current": args.version, "released_at": utc_now_iso()}

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open("w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2)
        handle.write("\n")

    _maybe_validate(manifest)

    print(f"Published app version {args.version}")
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
