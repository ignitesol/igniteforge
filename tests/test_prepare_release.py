"""Tests for the maintainer release preparation helpers."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import scripts.prepare_release as release
from scripts.prepare_release import (
    ReleasePreparationError,
    utc_version,
    validate_version,
    validate_version_order,
)
from update_versions import current_timestamp


class ReleaseMetadataTests(unittest.TestCase):
    """Keep source release versions deterministic and ordered."""

    def test_utc_version_normalizes_maintainer_timezones(self) -> None:
        # Two maintainers preparing at the same instant should get one identifier.
        local_time = datetime(
            2026,
            9,
            12,
            20,
            30,
            tzinfo=timezone(timedelta(hours=5, minutes=30)),
        )
        self.assertEqual(utc_version(local_time), "2026.09.12.150000")
        self.assertEqual(current_timestamp(local_time), "2026.09.12.150000")

    def test_validation_requires_the_requested_committed_version(self) -> None:
        # CI should reject a release if the requested tag and VERSION disagree.
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            version_path = base_dir / "VERSION"
            version_path.write_text("2026.09.12.153000\n", encoding="utf-8")

            with patch.object(release, "VERSION_PATH", version_path):
                self.assertIsNone(release.validate_release_files("2026.09.12.153000"))
                with self.assertRaisesRegex(
                    ReleasePreparationError, "VERSION contains"
                ):
                    release.validate_release_files("2026.09.12.153001")

    def test_invalid_calendar_version_is_rejected(self) -> None:
        # A timestamp-shaped typo still needs to represent a real date and time.
        with self.assertRaises(ReleasePreparationError):
            validate_version("2026.02.30.153000")

    def test_release_version_must_move_forward(self) -> None:
        # Reusing or lowering a public version would make upgrade order ambiguous.
        with self.assertRaisesRegex(ReleasePreparationError, "must be newer"):
            validate_version_order("2026.09.12.152959", "2026.09.12.153000")


class ReleaseWorkflowTests(unittest.TestCase):
    """Protect the reviewed-merge boundary that authorizes publication."""

    def test_workflow_publishes_only_when_version_reaches_main(self) -> None:
        # The release workflow should never run for an ordinary pull request.
        workflow = Path(".github/workflows/publish-release.yml").read_text(
            encoding="utf-8"
        )

        self.assertIn("branches:\n      - main", workflow)
        self.assertIn("paths:\n      - VERSION", workflow)
        self.assertNotIn("pull_request_target", workflow)
        self.assertIn("contents: write", workflow)
        self.assertIn("scripts/prepare_release.py validate", workflow)
        self.assertIn("gh release create", workflow)
        self.assertIn("--generate-notes", workflow)
        self.assertNotIn("--notes-file", workflow)
        # Branch creation events have no usable previous revision for validation.
        self.assertIn("0000000000000000000000000000000000000000", workflow)

    def test_local_script_does_not_require_github_cli(self) -> None:
        # Maintainers create the PR through the printed browser link.
        script = Path("scripts/prepare_release.py").read_text(encoding="utf-8")

        self.assertNotIn('run(["gh"', script)
        self.assertNotIn("gh pr create", script)
        self.assertIn("https://github.com/ignitesol/igniteforge/compare/", script)


if __name__ == "__main__":
    unittest.main()
