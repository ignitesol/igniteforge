#!/usr/bin/env python3
"""Validate required AI SDLC artifacts before implementation starts."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Dict, List, Sequence, Tuple
from urllib.parse import unquote, urlsplit

# Keep this file in sync with templates/root/tools/validate_ai_sdlc_artifacts.py.

# Match the date-prefixed artifact naming convention to recover the feature slug.
_DATE_PREFIX_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-(?P<slug>.+)$")

# Only these stage decisions are valid in the spec's Artifact Plan table.
_ARTIFACT_PLAN_DECISIONS = {"required", "inline", "not-needed", "defer"}

# Implementation only depends on these downstream stages from the Artifact Plan.
_IMPLEMENTATION_STAGE_KEYS: Sequence[str] = (
    "02-ux-designs/",
    "02-designs/",
    "04-test-plans/",
)

# Canonical stage-folder mapping used by the validator and the scaffolded docs.
_STAGE_DIRECTORIES: Dict[str, str] = {
    "02-ux-designs/": "docs/ai-sdlc/02-ux-designs",
    "02-designs/": "docs/ai-sdlc/02-designs",
    "03-tasks/": "docs/ai-sdlc/03-tasks",
    "04-test-plans/": "docs/ai-sdlc/04-test-plans",
    "05-reviews/": "docs/ai-sdlc/05-reviews",
    "06-releases/": "docs/ai-sdlc/06-releases",
}


def parse_frontmatter(text: str) -> Dict[str, str]:
    """Return a flat mapping of top-level YAML frontmatter keys."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}

    frontmatter: Dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        # Only top-level scalar keys are needed for these scaffolded docs.
        if line and not line[0].isspace() and ":" in line:
            key, value = line.split(":", 1)
            frontmatter[key.strip()] = value.strip()
    return frontmatter


def _live_markdown(text: str) -> str:
    """Ignore metadata, comments, and fenced examples when checking live instructions."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    if text.startswith("---\n"):
        parts = text.split("\n---", 1)
        if len(parts) == 2:
            text = parts[1].split("\n", 1)[-1]
    visible: List[str] = []
    fence = ""
    for line in text.splitlines():
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if marker:
            token = marker.group(1)
            if not fence:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence) and not line[marker.end():].strip():
                fence = ""
            continue
        if not fence:
            visible.append(line)
    return "\n".join(visible)


def _parse_artifact_plan(text: str) -> Tuple[Dict[str, Tuple[str, str]], List[str], bool]:
    """Keep malformed plans distinct from legacy specs that have no plan at all."""
    plan: Dict[str, Tuple[str, str]] = {}
    errors: List[str] = []
    inside = found = False
    seen = set()
    for line in _live_markdown(text).splitlines():
        stripped = line.strip()
        if stripped == "## Artifact Plan":
            if found:
                errors.append("duplicate Artifact Plan section")
            inside = found = True
            continue
        if inside and re.match(r"^#{1,2}\s", stripped):
            inside = False
        if not inside or not stripped.startswith("|"):
            continue
        columns = [column.strip() for column in stripped.strip("|").split("|")]
        if columns[0].lower() == "stage" or all(re.fullmatch(r":?-+:?", c) for c in columns):
            continue
        if len(columns) < 3:
            errors.append("Artifact Plan row needs Stage, Decision, and Why / Trigger")
            continue
        stage = _normalize_stage_key(columns[0])
        decision = _normalize_decision(columns[1])
        if not stage:
            errors.append(f"unknown Artifact Plan stage: {columns[0]}")
            continue
        if stage in seen:
            errors.append(f"{stage}: duplicate Artifact Plan row")
        seen.add(stage)
        if decision not in _ARTIFACT_PLAN_DECISIONS:
            errors.append(f"{stage}: invalid Artifact Plan decision `{decision}`")
            continue
        plan[stage] = (decision, "|".join(columns[2:]).strip())
    if found:
        errors.extend(f"{stage}: missing Artifact Plan row" for stage in _STAGE_DIRECTORIES if stage not in seen)
    return plan, errors, found


def extract_artifact_plan(text: str) -> Dict[str, Tuple[str, str]]:
    """Return valid rows for callers that only need the stage decisions."""
    return _parse_artifact_plan(text)[0]


def _implementation_blockers(text: str) -> List[str]:
    """Catch explicit coding blockers without blocking unrelated open questions."""
    blockers: List[str] = []
    # A decision's marker and its Blocks field may be on separate lines.
    for block in re.split(r"(?m)(?=^#{1,6}\s)", _live_markdown(text)):
        if not re.search(r"\[BLOCKER\]", block, re.I):
            continue
        plain = block.replace("*", "").replace("`", "")
        # A resolved decision may retain its old marker for historical context.
        if re.search(r"(?im)^\s*Status:\s*(?:resolved|closed|cancelled|decided)\b", plain):
            continue
        if re.search(r"\bBlocks:\s*(?:all\s+)?(?:implementation|coding)\b", plain, re.I):
            title = block.splitlines()[0].lstrip("# ") if block.splitlines() else "decision"
            blockers.append(title or "decision")
    return blockers


def _inline_guidance(spec_path: Path, link: str) -> str:
    """Read only the validated target section, so adjacent work cannot block this change."""
    parsed = urlsplit(link)
    path = (spec_path.parent / unquote(parsed.path)).resolve() if parsed.path else spec_path
    anchor = unquote(parsed.fragment)
    lines: List[str] = []
    level = 0
    for line in _live_markdown(path.read_text(encoding="utf-8")).splitlines():
        heading = re.match(r"^ {0,3}(#{1,6})\s", line)
        if heading:
            if level and len(heading.group(1)) <= level:
                break
            if not level and _heading_slugs(line) == [anchor]:
                level = len(heading.group(1))
        if level:
            lines.append(line)
    return "\n".join(lines)


def validate_implementation_artifacts(
    root: Path, task_doc: str = "", *, design_doc: str = "", spec_doc: str = ""
) -> int:
    """Check prerequisites from a task ledger, design, or specification."""
    failures: List[str] = []
    warnings: List[str] = []
    oks: List[str] = []
    root = root.resolve()
    entries = [
        (kind, ref)
        for kind, ref in (
            ("task", task_doc), ("design", design_doc), ("spec", spec_doc)
        )
        if ref
    ]
    # Python callers need the same one-entry rule as command-line callers.
    if len(entries) != 1:
        _print_validation_results(
            [], [], ["provide exactly one task, design, or spec document"]
        )
        return 1
    entry_kind, entry_reference = entries[0]
    # Check real paths before reading, including symlinks and absolute arguments.
    try:
        entry_path = (root / entry_reference).resolve()
        entry_path.relative_to(root)
    except (ValueError, OSError, RuntimeError):
        _print_validation_results(
            [], [], [f"{entry_reference}: invalid entry path or outside the repository root"]
        )
        return 1
    if not entry_path.is_file():
        _print_validation_results(
            [], [], [f"{entry_reference}: {entry_kind} document is missing"]
        )
        return 1
    oks.append(entry_reference)
    entry_text = entry_path.read_text(encoding="utf-8")
    entry_frontmatter = parse_frontmatter(entry_text)
    spec_reference = (
        entry_reference if entry_kind == "spec"
        else entry_frontmatter.get("related_spec", "").strip()
    )
    if not spec_reference:
        _print_validation_results(
            oks, [],
            [f"{entry_reference}: missing `related_spec` frontmatter for implementation validation"],
        )
        return 1
    # A local entry must not redirect validation to a spec outside the project.
    try:
        spec_path = (root / spec_reference).resolve()
        spec_path.relative_to(root)
    except (ValueError, OSError, RuntimeError):
        _print_validation_results(
            oks, [], [f"{spec_reference}: invalid spec path or outside the repository root"]
        )
        return 1
    if not spec_path.is_file():
        _print_validation_results(
            oks, [], [f"{spec_reference}: related spec document is missing"]
        )
        return 1
    if spec_reference not in oks:
        oks.append(spec_reference)
    spec_text = spec_path.read_text(encoding="utf-8")
    checked_documents = set()

    def check_blockers(path: Path, text: str) -> None:
        # One document can be both the entry and a required stage; report it only once.
        resolved = path.resolve()
        if resolved in checked_documents:
            return
        checked_documents.add(resolved)
        for title in _implementation_blockers(text):
            failures.append(f"{_relative_display_path(root, path)}: unresolved implementation blocker: {title}")

    check_blockers(entry_path, entry_text)
    check_blockers(spec_path, spec_text)
    artifact_plan, plan_errors, has_plan = _parse_artifact_plan(spec_text)
    failures.extend(plan_errors)
    if not has_plan:
        warnings.append(
            f"{spec_reference}: missing `Artifact Plan`; "
            "validated only entry/spec presence for implementation"
        )
        _print_validation_results(oks, warnings, failures)
        return 1 if failures else 0

    # The chosen entry must carry the execution record required by the feature.
    if (
        entry_kind == "design"
        and artifact_plan.get("02-designs/", ("", ""))[0] in {"not-needed", "inline"}
    ):
        # Existing designs can hold progress, but their use should not hide plan drift.
        warnings.append(
            "design entry disagrees with the Artifact Plan's `02-designs/` decision; "
            "confirm this execution entry and reconcile the plan if needed"
        )
    if (
        entry_kind != "task"
        and artifact_plan.get("03-tasks/", ("", ""))[0] == "required"
    ):
        failures.append("plan requires a task ledger; use --task-doc")
    if (
        entry_kind == "spec"
        and artifact_plan.get("02-designs/", ("", ""))[0] == "required"
    ):
        failures.append(
            "plan requires a technical design; use --design-doc or --task-doc"
        )

    for stage_key, (decision, reason) in artifact_plan.items():
        if decision in {"not-needed", "defer"} and not reason:
            failures.append(f"{stage_key}: `{decision}` requires a reason/trigger")
        if decision == "defer" and stage_key in (
            *_IMPLEMENTATION_STAGE_KEYS, "03-tasks/"
        ):
            failures.append(
                f"{stage_key}: resolve the deferred decision before implementing"
            )
        if decision == "inline":
            links = _inline_links(reason)
            if not links:
                failures.append(
                    f"{stage_key}: inline guidance requires a local Markdown link "
                    "with a heading anchor"
                )
            for link in links:
                problem = _resolve_inline_link(root, spec_path, link)
                if problem:
                    failures.append(f"{stage_key}: {problem}")
                else:
                    oks.append(f"{stage_key}: inline guidance {link}")
                    for title in _implementation_blockers(_inline_guidance(spec_path, link)):
                        failures.append(f"{stage_key}: {link}: unresolved implementation blocker: {title}")

    slug = _extract_feature_slug(spec_path)
    related_ux_design_reference = entry_frontmatter.get("related_ux_design", "").strip()
    related_design_reference = (
        design_doc if entry_kind == "design"
        else entry_frontmatter.get("related_design", "").strip()
    )
    for stage_key in _IMPLEMENTATION_STAGE_KEYS:
        decision, reason = artifact_plan.get(stage_key, ("", ""))
        if not decision:
            warnings.append(
                (
                    f"{spec_reference}: missing `{stage_key}` row in `Artifact Plan`; "
                    "skipping this stage's presence check"
                )
            )
            continue

        if not reason:
            warnings.append(
                (
                    f"{spec_reference}: `{stage_key}` Artifact Plan entry has no "
                    "reason/trigger"
                )
            )

        if decision != "required":
            warnings.append(
                (
                    f"{stage_key}: Artifact Plan decision is `{decision}`; "
                    "no standalone document required before implementation"
                )
            )
            continue

        stage_matches = _find_stage_documents(
            root=root,
            stage_key=stage_key,
            slug=slug,
            # Entry frontmatter can point at a renamed or newer artifact directly.
            explicit_reference=_explicit_stage_reference(
                stage_key=stage_key,
                ux_reference=related_ux_design_reference,
                design_reference=related_design_reference,
            ),
        )
        if not stage_matches:
            failures.append(
                (
                    f"docs/ai-sdlc/{stage_key}*-{slug}.md: required by the spec's "
                    "`Artifact Plan` but no document was found"
                )
            )
            continue

        stage_path = stage_matches[0]
        oks.append(_relative_display_path(root, stage_path))
        check_blockers(stage_path, stage_path.read_text(encoding="utf-8"))

    _print_validation_results(oks, warnings, failures)
    return 1 if failures else 0


def _inline_links(reason: str) -> List[str]:
    """Extract Markdown destinations, ignoring code examples and image links."""
    reason = re.sub(r"`+[^`]*`+", "", reason)
    # A quoted hover title is optional Markdown metadata, not part of the path.
    links = re.finditer(
        r'''(?<!!)\[[^\]\n]*\]\(\s*(?:<(?P<angle>[^<>\n]+)>|(?P<plain>[^\s<>)]*))'''
        r'''(?:\s+(?:"[^"\n]*"|'[^'\n]*'|\([^()\n]*\)))?\s*\)''',
        reason,
    )
    return [match.group("angle") or match.group("plain") or "" for match in links]


def _heading_slugs(text: str) -> List[str]:
    """Build heading anchors without counting headings inside code examples."""
    slugs: List[str] = []
    fence = ""
    for line in text.splitlines():
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if marker:
            token = marker.group(1)
            if not fence:
                fence = token
            elif (
                token[0] == fence[0] and len(token) >= len(fence)
                and not line[marker.end():].strip()
            ):
                fence = ""
            continue
        if fence:
            continue
        heading = re.match(r"^ {0,3}#{1,6}\s+(.+?)\s*$", line)
        if heading:
            title = re.sub(r"\s+#+$", "", heading.group(1)).lower()
            # Keep duplicates so an ambiguous destination fails rather than picking one.
            slug = "".join(
                c for c in title if c.isalnum() or c in " _-"
            ).replace(" ", "-")
            slugs.append(slug)
    return slugs


def _resolve_inline_link(root: Path, spec_path: Path, link: str) -> str:
    """Return a readable error for an unsafe or missing inline destination."""
    try:
        parts = urlsplit(link)
        if parts.scheme or parts.netloc or parts.query or not parts.fragment:
            return f"{link}: expected a local document link with a heading anchor"
        path = (
            (spec_path.parent / unquote(parts.path)).resolve()
            if parts.path else spec_path.resolve()
        )
        # Resolve symlinks too, so a seemingly local link cannot escape the project.
        path.relative_to(root.resolve())
    except ValueError:
        return f"{link}: invalid link or path outside the repository root"
    try:
        if not path.is_file():
            return f"{link}: inline document is missing"
        matches = _heading_slugs(path.read_text(encoding="utf-8")).count(
            unquote(parts.fragment)
        )
    except (OSError, UnicodeError, ValueError):
        return f"{link}: inline document cannot be read"
    if matches == 0:
        return f"{link}: inline heading is missing"
    if matches > 1:
        return f"{link}: inline heading is ambiguous"
    return ""


def parse_args() -> argparse.Namespace:
    """Parse CLI options for local and scripted validation runs."""
    parser = argparse.ArgumentParser(
        description="Validate AI SDLC artifact presence before implementation."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("."),
        help="AI SDLC workspace containing docs/ai-sdlc; the repo root unless .ai-tooling.local.json sets workspace_root (default: current directory).",
    )
    # Each entry has a different role; selecting two would hide which one owns progress.
    entry = parser.add_mutually_exclusive_group(required=True)
    for kind, folder in (
        ("task", "03-tasks"), ("design", "02-designs"), ("spec", "01-specs")
    ):
        entry.add_argument(
            f"--{kind}-doc",
            default="",
            help=f"Relative path to the implementation entry in docs/ai-sdlc/{folder}/.",
        )
    parser.add_argument(
        "--mode",
        default="implement",
        choices=["implement"],
        help="Validation mode (currently only: implement).",
    )
    return parser.parse_args()


def missing_workspace_message(root: Path) -> str:
    """Explain a --root without docs/ai-sdlc, or return an empty string."""
    if (root / "docs" / "ai-sdlc").is_dir():
        return ""
    # A repo whose workspace lives elsewhere has no docs/ai-sdlc of its own.
    return (
        f"No docs/ai-sdlc folder in {root}. If this project keeps its AI SDLC "
        "workspace outside the repository, pass --root <workspace> (see "
        "workspace_root in .ai-tooling.local.json), or run `igniteforge init` "
        "with --workspace DIR to set it up."
    )


def main() -> int:
    """CLI entrypoint."""
    args = parse_args()
    root = args.root.resolve()
    message = missing_workspace_message(root)
    if message:
        print(message, file=sys.stderr)
        return 1
    return validate_implementation_artifacts(
        root=root,
        task_doc=args.task_doc,
        design_doc=args.design_doc,
        spec_doc=args.spec_doc,
    )


def _extract_feature_slug(path: Path) -> str:
    """Return the stable feature slug used across stage folders."""
    match = _DATE_PREFIX_RE.match(path.stem)
    if match:
        return match.group("slug")
    return path.stem


def _find_stage_documents(
    root: Path,
    stage_key: str,
    slug: str,
    explicit_reference: str = "",
) -> List[Path]:
    """Resolve candidate stage documents using explicit refs, then slug fallback."""
    matches: List[Path] = []
    if explicit_reference and explicit_reference not in {
        "<path-or-na>",
        "N/A",
        "n/a",
    }:
        explicit_path = root / explicit_reference
        if explicit_path.is_file():
            matches.append(explicit_path)

    stage_dir = root / _STAGE_DIRECTORIES[stage_key]
    if stage_dir.exists():
        for candidate in sorted(stage_dir.glob(f"*-{slug}.md")):
            if candidate.is_file() and candidate not in matches:
                matches.append(candidate)

    return matches


def _explicit_stage_reference(
    stage_key: str,
    ux_reference: str,
    design_reference: str,
) -> str:
    """Return the task frontmatter reference that belongs to one stage."""
    if stage_key == "02-ux-designs/":
        return ux_reference
    if stage_key == "02-designs/":
        return design_reference
    return ""


def _normalize_decision(value: str) -> str:
    """Normalize one Artifact Plan decision cell for stable matching."""
    sanitized = value.replace("`", "").strip().lower()
    return re.sub(r"\s+", "-", sanitized)


def _normalize_stage_key(value: str) -> str:
    """Normalize one Artifact Plan stage cell into the canonical stage key."""
    sanitized = value.replace("`", "").strip()
    if sanitized in _STAGE_DIRECTORIES:
        return sanitized
    if sanitized.endswith("/") and sanitized[:-1] in _STAGE_DIRECTORIES:
        return sanitized[:-1]
    if not sanitized.endswith("/"):
        sanitized = f"{sanitized}/"
    if sanitized in _STAGE_DIRECTORIES:
        return sanitized
    return ""


def _print_validation_results(
    oks: Sequence[str],
    warnings: Sequence[str],
    failures: Sequence[str],
) -> None:
    """Render a grep-friendly validation summary for humans and scripts."""
    for path in oks:
        print(f"[OK] {path}")
    for message in warnings:
        print(f"[WARN] {message}")
    for message in failures:
        print(f"[FAIL] {message}")

    if failures:
        print(
            (
                "Validation failed: missing required AI SDLC artifacts before "
                "implementation."
            )
        )
        return

    if warnings:
        print(
            (
                "Validation passed with warnings: required implementation "
                "artifacts are present."
            )
        )
        return

    print("Validation passed: required implementation artifacts are present.")


def _relative_display_path(root: Path, path: Path) -> str:
    """Return a stable relative path for console output."""
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


if __name__ == "__main__":
    sys.exit(main())
