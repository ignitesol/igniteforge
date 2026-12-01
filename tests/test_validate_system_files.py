"""Unit tests for .ai-dev system-file validation CLI helpers."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.validate_system_files import (
    SYSTEM_FILE_RULES,
    validate_all,
    validate_system_file,
)


class ValidateSystemFilesTests(unittest.TestCase):
    """Tests for required section/file checks in .ai-dev validation."""

    def _write_valid_system_files(self, base_dir: Path) -> Path:
        """Create a complete, valid .ai-dev directory for test setup."""
        ai_dev_dir = base_dir / ".ai-dev"
        ai_dev_dir.mkdir(parents=True, exist_ok=True)

        for rule in SYSTEM_FILE_RULES:
            # Use real headings so section matching exercises production parsing.
            lines = [f"# {rule.filename}\n", "\n"]
            for section in rule.required_sections:
                lines.append(f"## {section}\n\n")
                lines.append("Section body\n\n")
            (ai_dev_dir / rule.filename).write_text("".join(lines), encoding="utf-8")

        return ai_dev_dir

    def test_validate_system_file_missing_file(self) -> None:
        """A missing system file should return the sentinel missing marker."""
        with TemporaryDirectory() as temp_dir:
            missing_sections, has_todo_markers = validate_system_file(
                Path(temp_dir) / ".ai-dev/ARCHITECTURE.md",
                ["Language & Framework Selection"],
            )
            self.assertEqual(missing_sections, ["<missing-file>"])
            self.assertFalse(has_todo_markers)

    def test_validate_all_passes_with_valid_files(self) -> None:
        """Validation should return success when all required files and sections exist."""
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            self._write_valid_system_files(base_dir)

            output = StringIO()
            with redirect_stdout(output):
                status = validate_all(base_dir, ".ai-dev")

            self.assertEqual(status, 0)
            self.assertIn("Validation passed", output.getvalue())

    def test_validate_all_fails_when_section_missing(self) -> None:
        """Validation should fail when a required section is absent."""
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            self._write_valid_system_files(base_dir)

            architecture = base_dir / ".ai-dev/ARCHITECTURE.md"
            architecture.write_text(
                "# ARCHITECTURE.md\n\n## Language & Framework Selection\n",
                encoding="utf-8",
            )

            output = StringIO()
            with redirect_stdout(output):
                status = validate_all(base_dir, ".ai-dev")

            self.assertEqual(status, 1)
            self.assertIn("[FAIL] .ai-dev/ARCHITECTURE.md", output.getvalue())

    def test_validate_all_fails_when_todo_markers_exist(self) -> None:
        """Validation should fail while skeleton TODO placeholders remain."""
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            self._write_valid_system_files(base_dir)

            legal = base_dir / ".ai-dev/LEGAL.md"
            legal.write_text(
                (
                    "# LEGAL.md\n\n"
                    "> **TODO**: fill this file.\n\n"
                    "## Data Classification\n\n"
                    "## Data Minimization\n\n"
                    "## Data Residency\n\n"
                    "## AI Model Constraints\n\n"
                    "## Escalation Triggers\n\n"
                ),
                encoding="utf-8",
            )

            output = StringIO()
            with redirect_stdout(output):
                status = validate_all(base_dir, ".ai-dev")

            self.assertEqual(status, 1)
            self.assertIn("contains TODO markers", output.getvalue())


if __name__ == "__main__":
    unittest.main()
