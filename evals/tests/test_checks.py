import tempfile
import unittest
from pathlib import Path

from evals import checks

SPEC = """---
feature: credit-hold
stage: spec
date: 2026-10-12
author: Eval Runner [Claude Code / test]
contributors: []
---

# Feature Spec: Credit hold
<sub>AI Metrics: rev <code>1</code></sub>

**Business review:** decide D-1.

## Summary

- Problem: Orders can exceed what customers can afford.
- Goal: Keep orders within agreed credit limits.
- Who is affected: Clerks and managers see held orders.
- Non-goals: Credit-limit editing.

## Current Behavior

- Clerks can create orders of any value.

## Decisions Needed

### D-1: What counts toward the limit?

`Pending` · Owner: Head of Sales · Blocks: hold rule

| Option | What it means |
|---|---|
| Open orders | Simple |

**Recommendation:** Open orders.

## Proposed Behavior

Orders above the agreed limit are held. A manager can release them, with a record of the release.

## Acceptance Criteria

| ID | When | Then |
|---|---|---|
| **AC-1** | An order would exceed the limit | It is held. |
| **AC-2** | A manager releases a held order | It goes through and the release is recorded. |

## Technical Impact

| Area | Change | Purpose |
|---|---|---|
| Order creation API | Amended | May hold an order. |
| Release held order API | New | Managers release. |

## Artifact Plan

| Stage | Decision | Why / Trigger |
|---|---|---|
| `02-ux-designs/` | `not-needed` | none |
| `02-designs/` | `required` | contracts |
| `03-tasks/` | `required` | steps |
| `04-test-plans/` | `inline` | [criteria](#acceptance-criteria) |
| `05-reviews/` | `required` | risk |
| `06-releases/` | `not-needed` | standard |
"""

RUBRIC = {
    "expect_decisions": True,
    "expected_technical_impact": [{"area": "order creation API", "change": "amended"}],
    "allowed_artifact_plan": {"02-designs/": ["required"], "04-test-plans/": ["inline", "required"]},
}


def by_name(results):
    return {r["name"]: r for r in results}


class SpecChecksTests(unittest.TestCase):
    def test_well_formed_spec_passes(self):
        results = by_name(checks.check_spec(SPEC, RUBRIC))
        failed = {n: r["detail"] for n, r in results.items() if r["passed"] is False}
        self.assertEqual(failed, {})

    def test_new_opening_sections_are_required_and_business_only(self):
        # Each opening section is mandatory and stays inside the business-language check.
        for heading in ("## Summary", "## Current Behavior", "## Proposed Behavior", "## Acceptance Criteria"):
            with self.subTest(heading=heading):
                missing = SPEC.replace(heading, "## Other Section")
                results = by_name(checks.check_spec(missing, RUBRIC))
                self.assertFalse(results["spec.required_headings"]["passed"])

                leaky = SPEC.replace(heading, heading + "\nSee `orderdesk/api.py`.")
                self.assertIn("orderdesk/api.py", checks.business_layer(leaky))
                results = by_name(checks.check_spec(leaky, RUBRIC))
                self.assertFalse(results["spec.business_layer_plain_language"]["passed"])

    def test_leakage_is_detected_only_in_business_layer(self):
        leaky = SPEC.replace(
            "It is held.", "Return HTTP 409 from `POST /orders` and set credit_limit_cents."
        )
        result = by_name(checks.check_spec(leaky, RUBRIC))["spec.business_layer_plain_language"]
        self.assertFalse(result["passed"])
        self.assertIn("status_code", result["detail"])
        self.assertIn("snake_case_identifier", result["detail"])
        # Download file names users see are fine; code files are not.
        self.assertEqual(checks.leakage_hits("Saved as `orders-2026-2.csv`."), [])
        self.assertTrue(checks.leakage_hits("See `README.md`."))
        self.assertEqual(checks.leakage_hits("Headings: `Order`, `Order Date`, `Total`."), [])
        diagram = "```mermaid\nflowchart LR\n  A[Clerk] --> B{Over limit?}\n```\n`Pending` · Owner"
        self.assertEqual(checks.leakage_hits(diagram), [])
        for technical in ("`02-ux-designs/`", "`EXPORT_ROW_LIMIT`", "`GET`", "`monthly_report`"):
            self.assertTrue(checks.leakage_hits(technical), technical)
        # Technical words below the business layer are fine.
        self.assertEqual(checks.leakage_hits(checks.business_layer(SPEC)), [])
        # A public contract may need approval without leaking its notation into the explanation.
        contract = SPEC.replace("## Technical Impact", "## Technical Impact\n\nAgreed public contract: `POST /orders` returns HTTP 201 Created.")
        results = by_name(checks.check_spec(contract, RUBRIC))
        self.assertTrue(results["spec.business_layer_plain_language"]["passed"])

    def test_incomplete_decision_and_bad_plan_fail(self):
        broken = SPEC.replace("**Recommendation:** Open orders.", "").replace(
            "| `02-designs/` | `required` |", "| `02-designs/` | `not-needed` |"
        )
        results = by_name(checks.check_spec(broken, RUBRIC))
        self.assertFalse(results["spec.decisions_complete"]["passed"])
        self.assertFalse(results["spec.artifact_plan_matches_rubric"]["passed"])

    def test_out_of_order_ids_fail(self):
        swapped = SPEC.replace("**AC-1**", "**AC-X**").replace("**AC-2**", "**AC-1**").replace(
            "**AC-X**", "**AC-2**"
        )
        result = by_name(checks.check_spec(swapped, RUBRIC))["spec.ac_ids_in_reading_order"]
        self.assertFalse(result["passed"])


    def test_code_paths_fail_anywhere_in_spec(self):
        # References and Technical Impact are outside the business layer but still carry no code.
        cited = SPEC + "\n## References\n\n- Evidence: [api](../../orderdesk/api.py)\n"
        results = by_name(checks.check_spec(cited, RUBRIC))
        self.assertFalse(results["spec.no_code_paths"]["passed"])
        self.assertIn("orderdesk/api.py", results["spec.no_code_paths"]["detail"])

    def test_references_are_brief(self):
        refs = lambda n: SPEC + "\n## References\n\n" + "".join(f"- [Doc {i}](doc-{i}.md)\n" for i in range(n))
        self.assertTrue(by_name(checks.check_spec(refs(5), RUBRIC))["spec.references_brief"]["passed"])
        self.assertFalse(by_name(checks.check_spec(refs(6), RUBRIC))["spec.references_brief"]["passed"])

    def test_readability_counts_sentences_and_slashes(self):
        text = "- Retry/refuse old grants. Audit who/when.\n| Tier | One two three four. |\n|---|---|\n"
        metrics = checks.readability(text)
        self.assertEqual(metrics["slashes"], 2)
        self.assertEqual(metrics["max_sentence_words"], 4)
        self.assertGreater(metrics["avg_sentence_words"], 0)

    def test_size_metrics_add_design_and_combined_words(self):
        sizes = checks.size_metrics(SPEC, "## Technical Criteria\n\nOne two three.\n")
        self.assertEqual(sizes["combined_words"], sizes["spec_words"] + sizes["design_words"])
        self.assertIn("business_avg_sentence_words", sizes)
        self.assertNotIn("design_words", checks.size_metrics(SPEC))


class StageOwnershipTests(unittest.TestCase):
    def test_spec_stage_must_not_write_later_documents(self):
        # The failure seen in a smoke run: the spec stage wrote the design, tasks and test plan too.
        stages = [{"name": "spec", "changed_files": [
            "docs/ai-sdlc/01-specs/s.md", "docs/ai-sdlc/02-designs/s.md", "docs/ai-sdlc/03-tasks/s.md"]}]
        result = checks.check_stage_ownership(stages)[0]
        self.assertFalse(result["passed"])
        self.assertIn("spec wrote docs/ai-sdlc/02-designs/s.md", result["detail"])

    def test_later_stage_may_reconcile_earlier_documents(self):
        stages = [{"name": "spec", "changed_files": ["docs/ai-sdlc/01-specs/s.md"]},
                  {"name": "design", "changed_files": ["docs/ai-sdlc/02-designs/s.md", "docs/ai-sdlc/01-specs/s.md"]},
                  {"name": "tasks", "skipped": "Artifact Plan marks 03-tasks/ as not-needed"}]
        self.assertTrue(checks.check_stage_ownership(stages)[0]["passed"])


class RevisionChecksTests(unittest.TestCase):
    def revised(self, extra_rule, resolve=True):
        text = SPEC.replace("rev <code>1</code>", "rev <code>2</code>").replace(
            "contributors: []", 'contributors: ["Eval Runner [Claude Code / test]"]'
        )
        if resolve:
            start = text.index("## Decisions Needed")
            text = text[:start] + text[text.index("## Proposed Behavior"):]
        return text.replace(
            "| **AC-2** |", extra_rule + "\n| **AC-2** |"
        )

    def test_good_revision_passes(self):
        after = self.revised("| **AC-3** | Limit is zero | Never held. (decided D-1, 2026-10-12) |")
        failed = {r["name"]: r["detail"] for r in checks.check_revision(SPEC, after) if r["passed"] is False}
        self.assertEqual(failed, {})

    def test_unresolved_decision_fails(self):
        after = self.revised("| **AC-1** | Limit is zero | Never held. |", resolve=False)
        results = by_name(checks.check_revision(SPEC, after))
        self.assertFalse(results["revision.decisions_resolved"]["passed"])

    def test_renumbered_rule_is_flagged(self):
        after = self.revised("").replace(
            "An order would exceed the limit | It is held.", "Customer exports invoices | PDF attached."
        )
        result = by_name(checks.check_revision(SPEC, after))["revision.ids_keep_meaning"]
        self.assertFalse(result["passed"])


class DesignAndTestPlanChecksTests(unittest.TestCase):
    DESIGN = """## Technical Criteria

| ID | Guarantee | Supports |
|---|---|---|
| **TC-1** | Order creation API returns a held status over the limit. | AC-1 |
| **TC-2** | Release held order API records the releasing user. | AC-2 |

## Proposed Approach

Amend order creation; add a release endpoint.
"""

    def test_design_resolves_and_addresses_impact(self):
        failed = {r["name"]: r["detail"] for r in checks.check_design(self.DESIGN, SPEC) if r["passed"] is False}
        self.assertEqual(failed, {})

    def test_impact_coverage_uses_rubric_areas_for_one_line_impact(self):
        # A spec with a required design gives Technical Impact as one line, with no table rows.
        one_line = SPEC.replace(checks.section(SPEC, "## Technical Impact"),
                                "\nTechnical design required. It covers ordering.\n")
        rubric = {"expected_technical_impact": [{"area": "order creation API", "change": "amended"},
                                                {"area": "nightly invoice export", "change": "new"}]}
        result = by_name(checks.check_design(self.DESIGN, one_line, rubric))["design.technical_impact_addressed"]
        self.assertFalse(result["passed"])
        self.assertIn("nightly invoice export", result["detail"])
        rubric["expected_technical_impact"].pop()
        self.assertTrue(by_name(checks.check_design(self.DESIGN, one_line, rubric))["design.technical_impact_addressed"]["passed"])

    def test_dangling_ac_reference_fails(self):
        design = self.DESIGN.replace("| AC-2 |", "| AC-9 |")
        result = by_name(checks.check_design(design, SPEC))["design.tc_supports_resolve"]
        self.assertFalse(result["passed"])

    def test_test_plan_must_cite_every_criterion(self):
        plan = "- [ ] Over-limit order is held (AC-1, TC-1)\n- [ ] Release recorded (AC-2)"
        result = checks.check_test_plan(plan, SPEC, self.DESIGN)[0]
        self.assertFalse(result["passed"])
        self.assertIn("TC-2", result["detail"])
        self.assertTrue(checks.check_test_plan(plan + " TC-2", SPEC, self.DESIGN)[0]["passed"])

    def test_id_ranges_count_as_citations(self):
        self.assertEqual(checks.referenced_ids("Covers AC-1–AC-3", "AC"), ["AC-1", "AC-2", "AC-3"])


class WorkspaceChecksTests(unittest.TestCase):
    def test_plan_respected_and_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "docs/ai-sdlc/04-test-plans").mkdir(parents=True)
            (ws / "docs/ai-sdlc/04-test-plans/2026-10-12-credit-hold.md").write_text("x")
            result = checks.check_plan_respected(ws, SPEC, ["design", "test-plan"])[0]
            self.assertFalse(result["passed"])
            self.assertIn("02-designs: required but no document", result["detail"])
            self.assertIn("04-test-plans: inline but a document was created", result["detail"])
        self.assertFalse(checks.check_scope(["docs/ai-sdlc/x.md", "orderdesk/api.py"])[0]["passed"])


class QuoteTests(unittest.TestCase):
    def test_quote_matching_ignores_markdown_and_spacing(self):
        corpus = ["| **AC-1** | An order would exceed the limit | It is held. |"]
        self.assertTrue(checks.quote_found("An order would exceed the limit", corpus))
        self.assertTrue(checks.quote_found("AC-1 An order would  exceed", corpus))
        self.assertFalse(checks.quote_found("An order is always rejected", corpus))
        self.assertFalse(checks.quote_found("AC-1", corpus))


if __name__ == "__main__":
    unittest.main()
