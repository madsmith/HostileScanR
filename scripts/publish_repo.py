#!/usr/bin/env python3
"""Deploy the resource repo to a remote server with scp (password prompt).

Copies the contents of the local repo (default build/resource_repo) into a remote
directory, e.g.:

    python scripts/publish_repo.py 203.0.113.10 /data/sites/hostiletarget/resources/

No SSH keys required - scp prompts for the password once. Provide the username as
user@host or via --user (default: root). The remote directory must already exist.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_REPO = Path("build/resource_repo")
DEFAULT_USER = "root"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Deploy the resource repo to a remote server via scp.",
    )
    parser.add_argument("host", help="Remote host: IP or user@IP.")
    parser.add_argument(
        "remote_path",
        help="Remote destination directory (must exist), e.g. /data/sites/hostiletarget/resources/",
    )
    parser.add_argument(
        "--user",
        default=None,
        help=f"SSH username (overrides user@host; default: {DEFAULT_USER}).",
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=DEFAULT_REPO,
        help=f"Local repo directory (default: {DEFAULT_REPO}).",
    )
    parser.add_argument("--port", type=int, default=22, help="SSH port (default: 22).")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if shutil.which("scp") is None:
        print("error: scp not found on PATH (install the OpenSSH client).", file=sys.stderr)
        return 1

    repo: Path = args.repo
    if not repo.is_dir():
        print(f"error: repo not found: {repo}", file=sys.stderr)
        return 1

    entries = sorted(repo.iterdir())
    if not entries:
        print(f"error: repo is empty: {repo}", file=sys.stderr)
        return 1

    host = args.host
    user = args.user
    if user is None and "@" in host:
        user, host = host.split("@", 1)
    if user is None:
        user = DEFAULT_USER

    remote = f"{user}@{host}:{args.remote_path}"

    cmd = ["scp", "-r"]
    if args.port != 22:
        cmd += ["-P", str(args.port)]
    cmd += [str(entry) for entry in entries]
    cmd.append(remote)

    print(f"Deploying {len(entries)} item(s) from {repo}/ to {remote}")
    print("  " + " ".join(cmd))
    # Inherit stdio so scp can prompt for the password on the console.
    result = subprocess.run(cmd)
    if result.returncode != 0:
        print(f"error: scp exited with code {result.returncode}", file=sys.stderr)
        return result.returncode

    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
