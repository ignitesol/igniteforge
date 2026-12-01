#!/usr/bin/env python3
"""Prepare a reviewed release PR or validate release metadata in CI."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from update_versions import write_dev_kit_version  # noqa: E402

VERSION_PATH = ROOT / "VERSION"
VERSION_PATTERN = re.compile(r"^\d{4}\.\d{2}\.\d{2}\.\d{6}$")


class ReleasePreparationError(RuntimeError):
    """Explain a release preparation problem without printing a traceback."""


def run(
    command: list[str],
    *,
    capture: bool = False,
    cwd: Path = ROOT,
) -> subprocess.CompletedProcess[str]:
    """Run one command from the repository root and stop on failure."""
    return subprocess.run(
        command,
        cwd=cwd,
        check=True,
        text=True,
        capture_output=capture,
    )


def git_output(*arguments: str) -> str:
    """Return trimmed output from a read-only Git command."""
    return run(["git", *arguments], capture=True).stdout.strip()


def validate_version(version: str) -> datetime:
    """Return the parsed release time after checking the public format."""
    if not VERSION_PATTERN.fullmatch(version):
        raise ReleasePreparationError(
            f"Invalid version {version!r}; expected YYYY.MM.DD.HHMMSS."
        )
    try:
        return datetime.strptime(version, "%Y.%m.%d.%H%M%S")
    except ValueError as error:
        raise ReleasePreparationError(
            f"Invalid release date in {version!r}."
        ) from error


def validate_version_order(version: str, previous_version: str) -> None:
    """Require each release identifier to move forward in time."""
    validate_version(version)
    validate_version(previous_version)
    if version <= previous_version:
        raise ReleasePreparationError(
            f"Release {version} must be newer than {previous_version}."
        )


def utc_version(now: datetime | None = None) -> str:
    """Create a timezone-independent timestamp for a new release."""
    value = now or datetime.now(timezone.utc)
    if value.tzinfo is None:
        # Tests and callers may supply a plain datetime; treat it as UTC explicitly.
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y.%m.%d.%H%M%S")


def validate_release_files(version: str, previous_version: str | None = None) -> None:
    """Confirm VERSION identifies a valid release newer than its predecessor."""
    validate_version(version)
    if previous_version is not None:
        validate_version_order(version, previous_version)
    committed_version = VERSION_PATH.read_text(encoding="utf-8").strip()
    if committed_version != version:
        raise ReleasePreparationError(
            f"VERSION contains {committed_version!r}, not {version!r}."
        )


def require_clean_current_main() -> None:
    """Ensure the release starts from the reviewed tip of origin/main."""
    if git_output("status", "--porcelain"):
        raise ReleasePreparationError(
            "The working tree must be clean before release preparation."
        )
    if git_output("branch", "--show-current") != "main":
        raise ReleasePreparationError("Run release preparation from the main branch.")
    run(["git", "fetch", "origin", "main", "--tags"])
    if git_output("rev-parse", "HEAD") != git_output("rev-parse", "origin/main"):
        raise ReleasePreparationError("Local main must exactly match origin/main.")


def prepare_release(version: str) -> None:
    """Create, validate, and push a focused release pull-request branch."""
    require_clean_current_main()
    validate_version(version)

    previous_version = VERSION_PATH.read_text(encoding="utf-8").strip()
    validate_version_order(version, previous_version)
    branch = f"release/{version}"
    if git_output("branch", "--list", branch):
        raise ReleasePreparationError(f"Local branch {branch} already exists.")
    if git_output("tag", "--list", version):
        raise ReleasePreparationError(f"Tag {version} already exists.")
    if git_output("ls-remote", "--heads", "origin", f"refs/heads/{branch}"):
        raise ReleasePreparationError(f"Remote branch {branch} already exists.")

    run(["git", "switch", "-c", branch])
    write_dev_kit_version(version)
    changed_paths = ["VERSION"]

    # Validate before publishing the branch so a broken release never becomes a PR.
    run([sys.executable, "-m", "unittest", "discover", "-s", "tests"])

    run(["git", "add", *changed_paths])
    run(["git", "commit", "-m", f"Prepare release {version}"])
    run(["git", "push", "--set-upstream", "origin", branch])

    # Git cannot create a GitHub PR, so give the maintainer the exact web page.
    compare_url = (
        "https://github.com/ignitesol/igniteforge/compare/" f"main...{branch}?expand=1"
    )
    print("Release branch prepared and pushed successfully.")
    print(f"Create the reviewed release PR at:\n{compare_url}")
    print(f"Use PR title: Release {version}")
    print(
        f"Important: merging that PR will automatically publish GitHub release {version}."
    )


def parse_args() -> argparse.Namespace:
    """Read the local preparation or CI validation operation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        nargs="?",
        choices=("prepare", "validate"),
        default="prepare",
    )
    parser.add_argument("--version", help="Use an explicit YYYY.MM.DD.HHMMSS version.")
    parser.add_argument(
        "--previous-version",
        help="Require the release version to be newer than this version.",
    )
    return parser.parse_args()


def main() -> None:
    """Run release preparation locally or metadata validation in CI."""
    args = parse_args()
    try:
        if args.command == "prepare":
            prepare_release(args.version or utc_version())
            return

        version = args.version or VERSION_PATH.read_text(encoding="utf-8").strip()
        validate_release_files(version, args.previous_version)
        print(f"Release metadata is valid for {version}.")
    except (ReleasePreparationError, OSError, subprocess.CalledProcessError) as error:
        print(f"Error: {error}", file=sys.stderr)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
