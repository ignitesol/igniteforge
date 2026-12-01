#!/usr/bin/env python3
"""Validate .ai-dev system files before AI-driven spec or plan generation."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Set


# Match markdown heading lines (`#` through `######`).
_HEADING_PATTERN = re.compile(r"^\s{0,3}#{1,6}\s+(?P<title>.+?)\s*$")
# Detect placeholder TODO markers left by skeleton templates.
_TODO_PATTERN = re.compile(r"\bTODO\b", re.IGNORECASE)


@dataclass(frozen=True)
class SystemFileRule:
    """Validation contract for a single .ai-dev markdown file."""

    filename: str
    required_sections: Sequence[str]


# Required file set and headings for each system file.
SYSTEM_FILE_RULES: Sequence[SystemFileRule] = (
    SystemFileRule(
        filename="ARCHITECTURE.md",
        required_sections=(
            "Language & Framework Selection",
            "Data Modeling Rules",
            "Service Architecture",
            "AI/ML Integration Conventions",
            "Deployment & Infrastructure",
            "Observability Standards",
            "Code Organization",
        ),
    ),
    SystemFileRule(
        filename="LEGAL.md",
        required_sections=(
            "Data Classification",
            "Data Minimization",
            "Data Residency",
            "AI Model Constraints",
            "Escalation Triggers",
        ),
    ),
    SystemFileRule(
        filename="SECURITY.md",
        required_sections=(
            "Data Classification Tiers",
            "Authentication & Authorization",
            "API Security Requirements",
            "Multi-Tenancy Isolation",
            "Encryption Standards",
            "Secrets Management",
            "Threat Modeling",
            "Security Testing",
        ),
    ),
)


def _normalize_heading(text: str) -> str:
    """Normalize heading text for stable comparisons across markdown styles."""
    # Strip common markdown emphasis wrappers before lowercasing.
    sanitized = re.sub(r"[`*_]", "", text)
    return re.sub(r"\s+", " ", sanitized).strip().lower()


def _extract_heading_set(content: str) -> Set[str]:
    """Extract normalized markdown headings from a file body."""
    headings: Set[str] = set()
    for line in content.splitlines():
        match = _HEADING_PATTERN.match(line)
        if match:
            headings.add(_normalize_heading(match.group("title")))
    return headings


def validate_system_file(
    path: Path, required_sections: Sequence[str]
) -> tuple[List[str], bool]:
    """Return missing sections and whether TODO placeholders remain."""
    if not path.exists():
        return ["<missing-file>"], False

    content = path.read_text(encoding="utf-8")
    headings = _extract_heading_set(content)
    missing_sections = [
        section
        for section in required_sections
        if _normalize_heading(section) not in headings
    ]
    has_todo_markers = bool(_TODO_PATTERN.search(content))
    return missing_sections, has_todo_markers


def validate_all(root: Path, ai_dev_dir: str) -> int:
    """Validate all required files and print a CI-friendly summary."""
    base_path = root / ai_dev_dir
    failures: Dict[str, Dict[str, object]] = {}

    for rule in SYSTEM_FILE_RULES:
        file_path = base_path / rule.filename
        missing_sections, has_todo_markers = validate_system_file(
            file_path, rule.required_sections
        )
        if missing_sections or has_todo_markers:
            failures[rule.filename] = {
                "missing_sections": missing_sections,
                "has_todo_markers": has_todo_markers,
            }
        else:
            print(f"[OK] {ai_dev_dir}/{rule.filename}")

    if failures:
        for filename, details in failures.items():
            relative_path = f"{ai_dev_dir}/{filename}"
            missing_sections = details["missing_sections"]
            has_todo_markers = details["has_todo_markers"]
            if missing_sections == ["<missing-file>"]:
                print(f"[FAIL] {relative_path}: file is missing")
                continue

            reasons: List[str] = []
            if missing_sections:
                joined = ", ".join(missing_sections)
                reasons.append(f"missing sections -> {joined}")
            if has_todo_markers:
                reasons.append("contains TODO markers")

            print(f"[FAIL] {relative_path}: {'; '.join(reasons)}")

        print(
            f"Validation failed: {len(failures)} file(s) need updates before plan generation."
        )
        return 1

    print("Validation passed: all required .ai-dev system files are present and well-formed.")
    return 0


def parse_args() -> argparse.Namespace:
    """Parse CLI options for local and CI validation runs."""
    parser = argparse.ArgumentParser(
        description="Validate .ai-dev system files used by AI planning workflows."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("."),
        help="Project root containing the .ai-dev directory (default: current directory).",
    )
    parser.add_argument(
        "--ai-dev-dir",
        default=".ai-dev",
        help="Relative path from root to system files directory (default: .ai-dev).",
    )
    return parser.parse_args()


def main() -> int:
    """CLI entrypoint."""
    args = parse_args()
    return validate_all(root=args.root.resolve(), ai_dev_dir=args.ai_dev_dir)


if __name__ == "__main__":
    sys.exit(main())
