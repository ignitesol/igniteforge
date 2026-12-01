#!/usr/bin/env python3
"""Update IgniteForge and VS Code extension versions from the current UTC time."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DEV_KIT_VERSION_PATH = ROOT / "VERSION"
VSIX_PACKAGE_PATH = ROOT / "vscode-extension" / "package.json"
VSIX_LOCK_PATH = ROOT / "vscode-extension" / "package-lock.json"


def current_timestamp(now: datetime | None = None) -> str:
    """Return the requested human-facing timestamp format."""
    value = now or datetime.now(timezone.utc)
    if value.tzinfo is not None:
        # UTC keeps release identifiers consistent across maintainer machines.
        value = value.astimezone(timezone.utc)
    return value.strftime("%Y.%m.%d.%H%M%S")


def vsix_semver_from_timestamp(timestamp: str) -> str:
    """Convert the timestamp into the SemVer form that VS Code accepts."""
    year, month, day, clock = timestamp.split(".")
    # Prefix the clock with a letter so SemVer does not treat its leading zero as invalid.
    return f"{int(year)}.{int(month)}.{int(day)}-v{clock}"


def write_dev_kit_version(timestamp: str) -> None:
    """Write the exact timestamp version used by IgniteForge manifests."""
    DEV_KIT_VERSION_PATH.write_text(f"{timestamp}\n", encoding="utf-8")


def load_json(path: Path) -> dict[str, Any]:
    """Load a JSON object from disk."""
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: dict[str, Any]) -> None:
    """Write JSON back in the repository's current readable style."""
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def write_vsix_version(timestamp: str) -> str:
    """Update extension package files and return the SemVer-safe version."""
    version = vsix_semver_from_timestamp(timestamp)
    package = load_json(VSIX_PACKAGE_PATH)
    package["version"] = version
    write_json(VSIX_PACKAGE_PATH, package)

    lock = load_json(VSIX_LOCK_PATH)
    lock["version"] = version
    # The root package entry mirrors package.json, so keep both in sync.
    lock.setdefault("packages", {}).setdefault("", {})["version"] = version
    write_json(VSIX_LOCK_PATH, lock)
    return version


def parse_args() -> argparse.Namespace:
    """Read which independent product versions should be refreshed."""
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    # Accept the old flag so existing release scripts can adopt the new name gradually.
    target.add_argument(
        "--igniteforge",
        "--dev-kit",
        dest="dev_kit",
        action="store_true",
        help="Update only the root VERSION file.",
    )
    target.add_argument(
        "--vsix", action="store_true", help="Update only VSIX package versions."
    )
    target.add_argument(
        "--all", action="store_true", help="Update IgniteForge and VSIX versions together."
    )
    parser.add_argument(
        "--timestamp",
        help="Use an explicit YYYY.MM.DD.HHMMSS timestamp instead of the current local time.",
    )
    return parser.parse_args()


def main() -> None:
    """Update the requested version files and print what changed."""
    args = parse_args()
    timestamp = args.timestamp or current_timestamp()

    if args.dev_kit or args.all:
        write_dev_kit_version(timestamp)
        print(f"igniteforge={timestamp}")

    if args.vsix or args.all:
        print(f"vsix={write_vsix_version(timestamp)}")


if __name__ == "__main__":
    main()
