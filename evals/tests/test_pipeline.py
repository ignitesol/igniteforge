"""Offline end-to-end test: real scaffold and checkpoints, fake agent and judge."""

import json
import tempfile
import unittest
from pathlib import Path

from evals import checks, judge, report, run_eval
from evals.agents import AgentResult
from evals.tests.test_checks import SPEC

DESIGN = """---
feature: credit-hold
stage: design
---

# Technical Design: Credit hold

## Technical Criteria

| ID | Guarantee | Supports |
|---|---|---|
| **TC-1** | Order creation API returns a held status over the limit. | AC-1 |
| **TC-2** | Release held order API records the releasing user. | AC-2 |
"""

TASKS = """---
feature: credit-hold
stage: tasks
related_spec: docs/ai-sdlc/01-specs/2026-10-12-credit-hold.md
related_design: docs/ai-sdlc/02-designs/2026-10-12-credit-hold.md
---

# Task Breakdown: credit-hold
"""


class FakeAgent:
    """Writes canned documents the way a skill run would."""

    name = "fake"

    def run(self, prompt, workspace, log_dir, timeout_s):
        docs = Path(workspace) / "docs" / "ai-sdlc"
        if "ai-sdlc-spec-author" in prompt and "Revise" in prompt:
            spec = docs / "01-specs" / "2026-10-12-credit-hold.md"
            text = spec.read_text().replace("rev <code>1</code>", "rev <code>2</code>")
            start = text.index("## Decisions Needed")
            text = text[:start] + text[text.index("## Proposed Behavior"):]
            text = text.replace(
                "| **AC-2** |", "| **AC-3** | Limit is zero | Never held. (decided D-1, 2026-10-12) |\n| **AC-2** |"
            )
            spec.write_text(text)
        elif "ai-sdlc-spec-author" in prompt:
            (docs / "01-specs" / "2026-10-12-credit-hold.md").write_text(SPEC)
        elif "ai-sdlc-design-author" in prompt:
            (docs / "02-designs" / "2026-10-12-credit-hold.md").write_text(DESIGN)
        elif "ai-sdlc-implementation-planner" in prompt:
            (docs / "03-tasks" / "2026-10-12-credit-hold.md").write_text(TASKS)
        return AgentResult(exit_code=0, duration_s=0.1, final_message="done", cost_usd=0.0)


def fake_judge_call(prompt, model, timeout_s):
    if prompt.startswith("You are a business owner"):
        return json.dumps({"answers": ["Over-limit orders are held.", "not stated", "not stated"]})
    return json.dumps({
        "items": [
            {"id": "C1", "verdict": "met", "artifact": "spec", "quote": "An order would exceed the limit", "reason": "row AC-1"},
            {"id": "C4", "verdict": "met", "artifact": "spec", "quote": "every release is emailed to finance", "reason": "fabricated"},
            {"id": "N1", "verdict": "avoided", "artifact": "", "quote": "", "reason": "no claim"},
        ],
        "reader": [{"q": 1, "verdict": "correct", "reason": "ok"}],
        "summary": "Fine.",
    })


class PipelineTests(unittest.TestCase):
    def test_full_docs_chain_with_fake_agent(self):
        scenario_dir = run_eval.SCENARIOS / "order-approvals"
        rubric = json.loads((scenario_dir / "rubric.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            workspace = run_dir / "workspace"
            run_dir.mkdir()
            run_eval.fresh_workspace(workspace, run_eval.REPO_ROOT)
            self.assertTrue((workspace / ".claude/skills/ai-sdlc-spec-author/SKILL.md").exists())

            run = {"run_id": "t", "scenario": "order-approvals", "agent": "fake", "model": None,
                   "igniteforge_ref": "working-tree", "date": "2026-10-12",
                   "requested_stages": run_eval.ORDER, "stages": [], "from": None}
            run_eval.run_stages(run, workspace, run_dir, FakeAgent(), scenario_dir, timeout_s=5)
            (run_dir / "run.json").write_text(json.dumps(run))

            outcomes = {s["name"]: s.get("skipped", "ran") for s in run["stages"]}
            self.assertEqual(outcomes["spec"], "ran")
            self.assertEqual(outcomes["revise"], "ran")
            self.assertEqual(outcomes["design"], "ran")
            self.assertEqual(outcomes["tasks"], "ran")
            self.assertIn("inline", outcomes["test-plan"])
            self.assertEqual(run_eval.stages_completed(workspace), ["design", "revise", "spec", "tasks"])
            self.assertEqual(run["status"], "complete")

            scored = run_eval.score(run_dir, rubric, run)
            results = {c["name"]: c for c in scored["checks"]}
            for name in ("spec.decisions_present", "revision.decisions_resolved",
                         "revision.metrics_incremented", "design.tc_supports_resolve",
                         "plan.respected_by_later_stages", "scope.docs_only"):
                self.assertTrue(results[name]["passed"], f"{name}: {results[name]['detail']}")
            self.assertIn("final_spec.business_layer_plain_language", results)
            self.assertIn("chain.validator_passes", results)

            artifacts = run_eval.collect_artifacts(workspace)
            self.assertEqual(set(artifacts), {"spec_initial", "spec", "design", "tasks"})
            grades = judge.judge_run(artifacts, rubric, model="test-judge", call=fake_judge_call)
            verdicts = {i["id"]: i["verdict"] for i in grades["items"]}
            self.assertEqual((verdicts["C1"], verdicts["C4"], verdicts["N1"]), ("met", "unsupported", "avoided"))
            # Items the fake judge skipped are reported, not silently dropped.
            self.assertEqual(verdicts["C2"], "ungraded")
            self.assertFalse(grades["complete"])
            self.assertIn("ungraded reader question 2", grades["validation_problems"])

            (run_dir / "checks.json").write_text(json.dumps(scored))
            (run_dir / "judge.json").write_text(json.dumps(grades))
            self.assertIn("unsupported (claimed met)", report.render_run(run, scored, grades))
            comparison = report.compare([run_dir])
            self.assertIn("- agent: `fake cli-default`", comparison)
            self.assertIn("- judge model: `test-judge`", comparison)
            self.assertIn("| C1 | 1/1 |", comparison)
            self.assertIn("| C2 | 0/1 | ungraded |", comparison)
            self.assertIn("1 incomplete", comparison)

            # Restarting from a checkpoint restores that stage's documents only.
            resumed = Path(tmp) / "resumed" / "workspace"
            run_eval.restore_workspace(resumed, run_dir, "revise")
            self.assertEqual(checks.stage_documents(resumed, "02-designs"), [])
            self.assertEqual(len(checks.stage_documents(resumed, "01-specs")), 1)
            # Later stages' checkpoints must not survive the restore.
            self.assertEqual(run_eval.stages_completed(resumed), ["revise", "spec"])

            # The same chain scored as a smoke run keeps only the end-to-end checks, all passing.
            # An empty rubric accepts the canned spec's plan; the rubric match is tested in test_checks.
            smoke = run_eval.score(run_dir, {}, dict(run, mode="smoke"))
            smoke_results = {c["name"]: c for c in smoke["checks"]}
            self.assertEqual(set(smoke_results), set(checks.SMOKE_CHECKS))
            failed = {n: c["detail"] for n, c in smoke_results.items() if c["passed"] is not True}
            self.assertEqual(failed, {})
            self.assertEqual(smoke["sizes"], {})


class ReaderAnswerTests(unittest.TestCase):
    def test_missing_answer_keeps_question_positions(self):
        self.assertEqual(judge._reader_answers({"answers": {"1": "a", "3": "c"}}, 3), ["a", "", "c"])
        self.assertEqual(judge._reader_answers({"answers": ["a", "b"]}, 3), ["a", "b", ""])


if __name__ == "__main__":
    unittest.main()
