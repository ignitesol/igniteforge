"""Unit tests for AI SDLC artifact validation before implementation."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import unittest

from tools.validate_ai_sdlc_artifacts import (
    extract_artifact_plan,
    missing_workspace_message,
    validate_implementation_artifacts,
)


class ValidateAiSdlcArtifactsTests(unittest.TestCase):
    """Tests for implementation-stage AI SDLC document presence checks."""

    def test_missing_workspace_points_to_workspace_root(self) -> None:
        # A repo whose docs live elsewhere should get directions, not a missing-file list.
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            message = missing_workspace_message(root)
            self.assertIn("--root <workspace>", message)
            self.assertIn(".ai-tooling.local.json", message)

            (root / "docs" / "ai-sdlc").mkdir(parents=True)
            self.assertEqual(missing_workspace_message(root), "")

    def _write_file(self, base_dir: Path, relative_path: str, content: str) -> Path:
        """Create one repo-local file used by the validator fixtures."""
        path = base_dir / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def _spec_text(
        self,
        ux_design_decision: str = "not-needed",
        design_decision: str = "required",
        test_plan_decision: str = "required",
    ) -> str:
        """Build a minimal spec with an Artifact Plan section."""
        return f"""---
feature: sample-feature
stage: spec
date: 2026-03-29
author: Example
contributors: []
reviewers: []
related_pr: <url-or-na>
related_issue: <url-or-id>
supersedes: <path-or-na>
---

# Feature Spec: sample-feature

## Artifact Plan

| Stage | Decision | Why / Trigger |
|---|---|---|
| `02-ux-designs/` | `{ux_design_decision}` | no major UI work |
| `02-designs/` | `{design_decision}` | architecture risk |
| `03-tasks/` | `required` | execution ledger |
| `04-test-plans/` | `{test_plan_decision}` | regression coverage |
| `05-reviews/` | `not-needed` | low risk |
| `06-releases/` | `not-needed` | no rollout impact |
"""

    def _task_text(self) -> str:
        """Build a minimal task doc with linked spec and design metadata."""
        return """---
feature: sample-feature
stage: tasks
date: 2026-03-29
author: Example
contributors: []
reviewers: []
related_pr: <url-or-na>
related_issue: <url-or-id>
related_spec: docs/ai-sdlc/01-specs/2026-03-29-sample-feature.md
related_ux_design: <path-or-na>
related_design: docs/ai-sdlc/02-designs/2026-03-29-sample-feature.md
---

# Task Breakdown: sample-feature
"""

    def test_artifact_plan_ignores_other_spec_tables(self) -> None:
        # Scenario and format examples must not override required downstream documents.
        before = """## Acceptance Criteria

| ID | Situation | Expected result |
|---|---|---|
| AC-1 | Export succeeds | Complete workbook |
| `02-designs/` | `not-needed` | Illustrative stage value, not a plan decision |

"""
        after = """
## Detailed Contracts

| Field | Value | Meaning |
|---|---|---|
| `04-test-plans/` | `not-needed` | Example value outside the Artifact Plan |
"""
        spec_text = self._spec_text().replace(
            "## Artifact Plan", before + "## Artifact Plan"
        ) + after

        artifact_plan = extract_artifact_plan(spec_text)

        self.assertEqual(len(artifact_plan), 6)
        self.assertEqual(artifact_plan["02-designs/"][0], "required")
        self.assertEqual(artifact_plan["04-test-plans/"][0], "required")

    def test_validation_passes_when_required_docs_exist(self) -> None:
        """Required design and test-plan docs should satisfy the gate."""
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            self._write_file(
                base_dir,
                "docs/ai-sdlc/01-specs/2026-03-29-sample-feature.md",
                self._spec_text(),
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/03-tasks/2026-03-29-sample-feature.md",
                self._task_text(),
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/02-designs/2026-04-01-sample-feature.md",
                "# design\n",
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/04-test-plans/2026-04-02-sample-feature.md",
                "# test plan\n",
            )

            output = StringIO()
            with redirect_stdout(output):
                status = validate_implementation_artifacts(
                    base_dir,
                    "docs/ai-sdlc/03-tasks/2026-03-29-sample-feature.md",
                )

            self.assertEqual(status, 0)
            self.assertIn("Validation passed", output.getvalue())
            self.assertIn(
                "docs/ai-sdlc/02-designs/2026-04-01-sample-feature.md",
                output.getvalue(),
            )

    def test_validation_fails_when_required_design_doc_is_missing(self) -> None:
        """A missing required design doc should block implementation."""
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            self._write_file(
                base_dir,
                "docs/ai-sdlc/01-specs/2026-03-29-sample-feature.md",
                self._spec_text(),
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/03-tasks/2026-03-29-sample-feature.md",
                self._task_text(),
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/04-test-plans/2026-04-02-sample-feature.md",
                "# test plan\n",
            )

            output = StringIO()
            with redirect_stdout(output):
                status = validate_implementation_artifacts(
                    base_dir,
                    "docs/ai-sdlc/03-tasks/2026-03-29-sample-feature.md",
                )

            self.assertEqual(status, 1)
            self.assertIn(
                "[FAIL] docs/ai-sdlc/02-designs/*-sample-feature.md", output.getvalue()
            )

    def test_validation_warns_when_spec_has_no_artifact_plan(self) -> None:
        """Legacy specs without an Artifact Plan should warn instead of fail."""
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            self._write_file(
                base_dir,
                "docs/ai-sdlc/01-specs/2026-03-29-sample-feature.md",
                (
                    "---\n"
                    "feature: sample-feature\n"
                    "stage: spec\n"
                    "related_pr: <url-or-na>\n"
                    "---\n\n"
                    "# Feature Spec: sample-feature\n"
                ),
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/03-tasks/2026-03-29-sample-feature.md",
                self._task_text(),
            )

            output = StringIO()
            with redirect_stdout(output):
                status = validate_implementation_artifacts(
                    base_dir,
                    "docs/ai-sdlc/03-tasks/2026-03-29-sample-feature.md",
                )

            self.assertEqual(status, 0)
            self.assertIn("missing `Artifact Plan`", output.getvalue())
            self.assertIn("Validation passed with warnings", output.getvalue())

    def test_validation_allows_not_needed_test_plan(self) -> None:
        """Optional downstream docs should not block when the plan says not-needed."""
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            self._write_file(
                base_dir,
                "docs/ai-sdlc/01-specs/2026-03-29-sample-feature.md",
                self._spec_text(test_plan_decision="not-needed"),
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/03-tasks/2026-03-29-sample-feature.md",
                self._task_text(),
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/02-designs/2026-04-01-sample-feature.md",
                "# design\n",
            )

            output = StringIO()
            with redirect_stdout(output):
                status = validate_implementation_artifacts(
                    base_dir,
                    "docs/ai-sdlc/03-tasks/2026-03-29-sample-feature.md",
                )

            self.assertEqual(status, 0)
            self.assertIn("`not-needed`", output.getvalue())
            self.assertNotIn("[FAIL]", output.getvalue())

    def test_validation_passes_when_required_ux_doc_exists(self) -> None:
        """A required UX design doc should satisfy the implementation gate."""
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            self._write_file(
                base_dir,
                "docs/ai-sdlc/01-specs/2026-03-29-sample-feature.md",
                self._spec_text(ux_design_decision="required"),
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/03-tasks/2026-03-29-sample-feature.md",
                self._task_text(),
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/02-ux-designs/2026-04-01-sample-feature.md",
                "# ux design\n",
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/02-designs/2026-04-01-sample-feature.md",
                "# design\n",
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/04-test-plans/2026-04-02-sample-feature.md",
                "# test plan\n",
            )

            output = StringIO()
            with redirect_stdout(output):
                status = validate_implementation_artifacts(
                    base_dir,
                    "docs/ai-sdlc/03-tasks/2026-03-29-sample-feature.md",
                )

            self.assertEqual(status, 0)
            self.assertIn(
                "docs/ai-sdlc/02-ux-designs/2026-04-01-sample-feature.md",
                output.getvalue(),
            )

    def test_validation_fails_when_required_ux_doc_is_missing(self) -> None:
        """A missing required UX design doc should block implementation."""
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            self._write_file(
                base_dir,
                "docs/ai-sdlc/01-specs/2026-03-29-sample-feature.md",
                self._spec_text(ux_design_decision="required"),
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/03-tasks/2026-03-29-sample-feature.md",
                self._task_text(),
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/02-designs/2026-04-01-sample-feature.md",
                "# design\n",
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/04-test-plans/2026-04-02-sample-feature.md",
                "# test plan\n",
            )

            output = StringIO()
            with redirect_stdout(output):
                status = validate_implementation_artifacts(
                    base_dir,
                    "docs/ai-sdlc/03-tasks/2026-03-29-sample-feature.md",
                )

            self.assertEqual(status, 1)
            self.assertIn(
                "[FAIL] docs/ai-sdlc/02-ux-designs/*-sample-feature.md",
                output.getvalue(),
            )

    def test_validation_honors_explicit_related_ux_design_reference(self) -> None:
        """Task frontmatter can point to the exact UX handoff document."""
        with TemporaryDirectory() as temp_dir:
            base_dir = Path(temp_dir)
            task_text = self._task_text().replace(
                "related_ux_design: <path-or-na>",
                (
                    "related_ux_design: "
                    "docs/ai-sdlc/02-ux-designs/2026-04-03-renamed-ux.md"
                ),
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/01-specs/2026-03-29-sample-feature.md",
                self._spec_text(ux_design_decision="required"),
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/03-tasks/2026-03-29-sample-feature.md",
                task_text,
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/02-ux-designs/2026-04-03-renamed-ux.md",
                "# ux design\n",
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/02-designs/2026-04-01-sample-feature.md",
                "# design\n",
            )
            self._write_file(
                base_dir,
                "docs/ai-sdlc/04-test-plans/2026-04-02-sample-feature.md",
                "# test plan\n",
            )

            output = StringIO()
            with redirect_stdout(output):
                status = validate_implementation_artifacts(
                    base_dir,
                    "docs/ai-sdlc/03-tasks/2026-03-29-sample-feature.md",
                )

            self.assertEqual(status, 0)
            self.assertIn(
                "docs/ai-sdlc/02-ux-designs/2026-04-03-renamed-ux.md",
                output.getvalue(),
            )


class ExecutionEntryTests(unittest.TestCase):
    """Exercise the same implementation gate through all three entry routes."""

    def setUp(self) -> None:
        # Keep each case isolated, with no required standalone stages by default.
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.spec = "docs/ai-sdlc/01-specs/2026-11-09-example.md"
        self.design = "docs/ai-sdlc/02-designs/renamed-design.md"
        self.task = "docs/ai-sdlc/03-tasks/2026-11-09-example.md"
        self.rows = {
            stage: ("not-needed", "no extra work")
            for stage in ("02-ux-designs/", "02-designs/", "03-tasks/",
                          "04-test-plans/", "05-reviews/", "06-releases/")
        }
        self.write(self.design, f"---\nrelated_spec: {self.spec}\n---\n## Validation and Rollout\n")
        self.write(self.task, f"---\nrelated_spec: {self.spec}\n---\n")

    def write(self, name: str, text: str) -> None:
        """Create a fixture document, including its parent folders."""
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def validate(self, kind: str = "spec", extra: str = "") -> tuple:
        """Write the requested artifact decisions and capture actionable messages."""
        table = "\n".join(f"| `{key}` | {decision} | {reason} |"
                          for key, (decision, reason) in self.rows.items())
        self.write(self.spec, "## Artifact Plan\n\n| Stage | Decision | Why / Trigger |\n"
                   "|---|---|---|\n" + table + "\n\n## Validation and Rollout\n" + extra)
        output = StringIO()
        with redirect_stdout(output):
            result = validate_implementation_artifacts(
                self.root, **{f"{kind}_doc": getattr(self, kind)}
            )
        return result, output.getvalue()

    def validate_saved(self, kind: str = "spec") -> tuple:
        """Validate a hand-edited fixture without replacing its malformed content."""
        output = StringIO()
        with redirect_stdout(output):
            status = validate_implementation_artifacts(
                self.root, **{f"{kind}_doc": getattr(self, kind)}
            )
        return status, output.getvalue()

    def test_present_plan_rejects_invalid_missing_and_duplicate_rows(self) -> None:
        # A typo or duplicate must not silently remove a prerequisite from the gate.
        self.validate()
        original = (self.root / self.spec).read_text()
        mutations = (
            (original.replace("not-needed", "requried", 1), "invalid Artifact Plan decision"),
            (original.replace("| `03-tasks/` | not-needed | no extra work |", ""), "03-tasks/: missing"),
            (original.replace("| `03-tasks/`", "| `unknown-stage/`"), "unknown Artifact Plan stage"),
            (original.replace("## Validation and Rollout", "| `03-tasks/` | required | duplicate |\n\n## Validation and Rollout"), "duplicate Artifact Plan row"),
            ("## Artifact Plan\n", "missing Artifact Plan row"),
            (original + "\n## Artifact Plan\n", "duplicate Artifact Plan section"),
        )
        for text, message in mutations:
            with self.subTest(message=message):
                self.write(self.spec, text)
                status, output = self.validate_saved()
                self.assertEqual(status, 1)
                self.assertIn(message, output)

    def test_plan_examples_in_fences_and_comments_are_not_live_rows(self) -> None:
        # Documentation examples must not overwrite the real prerequisite choices.
        example = "## Artifact Plan\n| `02-designs/` | nonsense | example |\n"
        self.validate(extra="```markdown\n" + example + "```\n<!--\n" + example + "-->\n")
        self.assertEqual(self.validate_saved()[0], 0)

    def test_explicit_implementation_blockers_stop_all_entry_routes(self) -> None:
        # Business blockers must remain effective even without a task ledger.
        for kind in ("spec", "design", "task"):
            with self.subTest(entry=kind):
                status, output = self.validate(kind, "### D-1: Decide permissions\n[BLOCKER] · Owner: Product · Blocks: implementation\n")
                self.assertEqual(status, 1)
                self.assertIn("unresolved implementation blocker: D-1", output)

    def test_legacy_spec_blocker_is_not_bypassed_by_missing_plan(self) -> None:
        # Legacy compatibility permits a missing plan, not an explicit coding blocker.
        self.write(self.spec, "### D-1: Permission decision\n[BLOCKER]\nBlocks: coding\n")
        status, output = self.validate_saved()
        self.assertEqual(status, 1)
        self.assertIn("missing `Artifact Plan`", output)
        self.assertIn("unresolved implementation blocker", output)

    def test_nonblocking_questions_release_blocks_and_examples_do_not_stop_coding(self) -> None:
        # The gate handles explicit whole-implementation blockers; narrower scopes need review.
        examples = (
            "### D-1: Future work\nPending · Blocks: nothing in this change\n",
            "### D-1: Deployment approval\n[BLOCKER] · Blocks: release\n",
            "```markdown\n### D-1: Example\n[BLOCKER] · Blocks: implementation\n```\n",
            "<!-- [BLOCKER] · Blocks: implementation -->\n",
            "### D-1: Historical decision\nStatus: Resolved\nPreviously [BLOCKER] · Blocks: implementation\n",
        )
        for extra in examples:
            with self.subTest(extra=extra):
                self.assertEqual(self.validate(extra=extra)[0], 0)

    def test_blocker_in_required_supporting_document_stops_coding(self) -> None:
        # Check the linked test plan even when it is not the selected execution entry.
        self.rows["04-test-plans/"] = ("required", "validation")
        self.write("docs/ai-sdlc/04-test-plans/2026-11-09-example.md",
                   "### TD-1: Test account access\n`[BLOCKER]`\n**Blocks:** implementation\n")
        status, output = self.validate()
        self.assertEqual(status, 1)
        self.assertIn("TD-1", output)

    def test_inline_guidance_blocks_only_for_its_selected_section(self) -> None:
        # A shared guidance document can contain unrelated blockers under other headings.
        self.rows["04-test-plans/"] = ("inline", "[validation](../shared.md#validation)")
        self.write("docs/ai-sdlc/shared.md", "## Validation\nTests are ready.\n\n## Other feature\n[BLOCKER] · Blocks: implementation\n")
        self.assertEqual(self.validate()[0], 0)
        self.write("docs/ai-sdlc/shared.md", "## Validation\n### TD-1: Test account\n[BLOCKER] · Blocks: coding\n\n## Other feature\nReady.\n")
        status, output = self.validate()
        self.assertEqual(status, 1)
        self.assertIn("unresolved implementation blocker: TD-1", output)

    def test_required_stage_directory_is_not_an_artifact(self) -> None:
        # A matching directory must neither satisfy a required document nor crash the check.
        self.rows["04-test-plans/"] = ("required", "validation")
        (self.root / "docs/ai-sdlc/04-test-plans/2026-11-09-example.md").mkdir(parents=True)
        status, output = self.validate()
        self.assertEqual(status, 1)
        self.assertIn("required by the spec", output)

    def test_entries_follow_required_execution_route(self) -> None:
        # A design entry is its own required design, even with a different filename.
        self.assertEqual(self.validate()[0], 0)
        self.rows["02-designs/"] = ("required", "technical contracts")
        self.assertEqual(self.validate("design")[0], 0)
        status, output = self.validate()
        self.assertEqual(status, 1)
        self.assertIn("use --design-doc", output)
        self.rows["02-designs/"] = ("not-needed", "simple change")
        self.rows["03-tasks/"] = ("required", "execution ledger")
        for kind in ("spec", "design"):
            with self.subTest(kind=kind):
                status, output = self.validate(kind)
                self.assertEqual(status, 1)
                self.assertIn("use --task-doc", output)
        self.assertEqual(self.validate("task")[0], 0)

    def test_inline_destinations_across_all_stages(self) -> None:
        # Later review/release guidance is checked too, without requiring separate files.
        for stage in self.rows:
            for link in ("#validation-and-rollout",
                         "../02-designs/renamed-design.md#validation-and-rollout"):
                with self.subTest(stage=stage, link=link):
                    self.rows[stage] = ("inline", f"Use [guidance]({link}).")
                    self.assertEqual(self.validate()[0], 0)
            self.rows[stage] = ("not-needed", "no extra work")

    def test_invalid_inline_destinations_fail(self) -> None:
        # A valid link beside a broken one must not hide the broken handoff.
        for reason, expected in (
            ("read the design", "requires a local Markdown link"),
            ("`[example](#validation-and-rollout)`", "requires a local Markdown link"),
            ("[file](missing.md#validation)", "document is missing"),
            ("[heading](#absent)", "heading is missing"),
            ("[a](#validation-and-rollout) [b](#absent)", "heading is missing"),
            ("[external](https://example.org/doc#validation)", "expected a local"),
            ("[no section](../02-designs/renamed-design.md)", "heading anchor"),
            ("[escape](../../../../outside.md#validation)", "outside the repository"),
        ):
            with self.subTest(reason=reason):
                self.rows["04-test-plans/"] = ("inline", reason)
                status, output = self.validate()
                self.assertEqual(status, 1)
                self.assertIn(expected, output)

    def test_heading_slugs_and_ambiguity(self) -> None:
        # Fenced examples are not headings; duplicate real headings are ambiguous.
        self.rows["04-test-plans/"] = ("inline", "[checks](#validation-and-rollout)")
        self.assertEqual(self.validate(extra="\n```markdown\n## Validation and Rollout\n```\n")[0], 0)
        status, output = self.validate(extra="\n### Validation and Rollout\n")
        self.assertEqual(status, 1)
        self.assertIn("ambiguous", output)
        self.rows["04-test-plans/"] = ("inline", "[checks](#checks-errors--retries)")
        self.assertEqual(self.validate(extra="\n### Checks: Errors & Retries ###\n")[0], 0)

    def test_underscores_and_titled_inline_links(self) -> None:
        # Preview-generated anchors retain underscores; hover titles do not change destinations.
        for title in (' "Hover title"', " 'Hover title'", " (Hover title)", ""):
            with self.subTest(title=title):
                self.rows["04-test-plans/"] = (
                    "inline", f"[checks](#related_spec-handling{title})"
                )
                self.assertEqual(
                    self.validate(extra="\n## related_spec handling\n")[0], 0
                )
        self.rows["04-test-plans/"] = (
            "inline",
            '[checks](../02-designs/renamed-design.md#validation-and-rollout "Tests")',
        )
        self.assertEqual(self.validate()[0], 0)
        self.rows["04-test-plans/"] = ("inline", '[checks](#missing "Tests")')
        status, output = self.validate()
        self.assertEqual(status, 1)
        self.assertIn("inline heading is missing", output)

    def test_design_entry_warns_when_plan_skips_separate_design(self) -> None:
        # Expose disagreement without discarding a useful existing execution record.
        for decision, reason in (
            ("not-needed", "simple change"),
            ("inline", "[approach](#validation-and-rollout)"),
        ):
            with self.subTest(decision=decision):
                self.rows["02-designs/"] = (decision, reason)
                status, output = self.validate("design")
                self.assertEqual(status, 0)
                self.assertIn("[WARN] design entry disagrees", output)

    def test_entry_and_related_spec_cannot_escape_repository(self) -> None:
        # Both typed arguments and frontmatter references must stay in the project.
        with TemporaryDirectory() as outside:
            target = Path(outside) / "external.md"
            target.write_text("# External document\n", encoding="utf-8")
            (self.root / "linked.md").symlink_to(target)
            for kind in ("task", "design", "spec"):
                for reference in (str(target), "linked.md"):
                    with self.subTest(kind=kind, reference=reference):
                        output = StringIO()
                        with redirect_stdout(output):
                            status = validate_implementation_artifacts(
                                self.root, **{f"{kind}_doc": reference}
                            )
                        self.assertEqual(status, 1)
                        self.assertIn("outside the repository root", output.getvalue())
            for kind in ("task", "design"):
                for reference in (str(target), "linked.md"):
                    with self.subTest(kind=kind, related_spec=reference):
                        self.write(
                            getattr(self, kind),
                            f"---\nrelated_spec: {reference}\n---\n",
                        )
                        output = StringIO()
                        with redirect_stdout(output):
                            status = validate_implementation_artifacts(
                                self.root, **{f"{kind}_doc": getattr(self, kind)}
                            )
                        self.assertEqual(status, 1)
                        self.assertIn("outside the repository root", output.getvalue())

    def test_symlink_cannot_escape_root(self) -> None:
        # Resolve the file itself, not just the visible local link path.
        with TemporaryDirectory() as outside:
            target = Path(outside) / "outside.md"
            target.write_text("## Validation\n", encoding="utf-8")
            (self.root / "linked.md").symlink_to(target)
            self.rows["04-test-plans/"] = ("inline", "[checks](../../../linked.md#validation)")
            status, output = self.validate()
            self.assertEqual(status, 1)
            self.assertIn("outside the repository", output)

    def test_reasons_and_deferred_prerequisites(self) -> None:
        # Deferred review/release work can wait, but execution prerequisites cannot.
        for stage in self.rows:
            for decision in ("not-needed", "defer"):
                with self.subTest(stage=stage, decision=decision):
                    self.rows[stage] = (decision, "")
                    status, output = self.validate()
                    self.assertEqual(status, 1)
                    self.assertIn("requires a reason/trigger", output)
            self.rows[stage] = ("defer", "resolve at review")
            status, output = self.validate()
            if stage in ("05-reviews/", "06-releases/"):
                self.assertEqual(status, 0)
            else:
                self.assertEqual(status, 1)
                self.assertIn("resolve the deferred decision", output)
            self.rows[stage] = ("not-needed", "no extra work")

    def test_cli_requires_exactly_one_entry(self) -> None:
        # Exercise argument parsing, not only the Python function used by evals.
        script = Path(__file__).resolve().parents[1] / "tools/validate_ai_sdlc_artifacts.py"
        for flags in ([], ["--spec-doc", "spec.md", "--design-doc", "design.md"]):
            result = subprocess.run([sys.executable, str(script), *flags], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
        self.validate()
        result = subprocess.run([sys.executable, str(script), "--root", str(self.root),
                                 "--spec-doc", self.spec], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_cli_design_entry_and_blocking_decisions(self) -> None:
        # Smoke-test real commands for design/spec/task selection and broken guidance.
        script = Path(__file__).resolve().parents[1] / "tools/validate_ai_sdlc_artifacts.py"
        cases = (
            ("design", "required", "not-needed", 0),
            ("spec", "required", "not-needed", 1),
            ("task", "not-needed", "required", 0),
            ("design", "defer", "not-needed", 1),
        )
        for kind, design_decision, tasks_decision, expected in cases:
            with self.subTest(kind=kind, design=design_decision, tasks=tasks_decision):
                self.rows["02-designs/"] = (design_decision, "resolve contracts")
                self.rows["03-tasks/"] = (tasks_decision, "track execution")
                self.validate(kind)
                result = subprocess.run(
                    [sys.executable, str(script), "--root", str(self.root),
                     f"--{kind}-doc", getattr(self, kind), "--mode", "implement"],
                    capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, expected, result.stdout + result.stderr)

        self.rows["02-designs/"] = ("not-needed", "simple change")
        self.rows["03-tasks/"] = ("not-needed", "simple change")
        self.rows["04-test-plans/"] = ("inline", "[checks](#missing)")
        self.validate("design")
        result = subprocess.run(
            [sys.executable, str(script), "--root", str(self.root),
             "--design-doc", self.design], capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("inline heading is missing", result.stdout)


if __name__ == "__main__":
    unittest.main()
