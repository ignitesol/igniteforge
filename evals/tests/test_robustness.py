"""Regression tests for harness weaknesses found in review: each reproduces the reported case."""

import json
import tempfile
import unittest
from pathlib import Path

from evals import checks, judge, report, run_eval
from evals.agents import AgentResult
from evals.tests.test_checks import SPEC

RUBRIC_ITEMS = {"must_capture": [{"id": "C1"}, {"id": "C2"}], "must_not_invent": [{"id": "N1"}]}


class JudgeValidationTests(unittest.TestCase):
    def test_generic_items_are_graded_for_every_scenario(self):
        # Self-description and mechanism leakage are judged even when a rubric lists neither.
        items = judge._rubric_items({"must_not_invent": [{"id": "N1", "text": "x"}]}, revised=False)
        self.assertEqual([i["id"] for i in items["must_not_invent"]], ["N1", "G1", "G2"])
        self.assertEqual([i["id"] for i in judge._rubric_items({}, revised=False)["must_not_invent"]],
                         ["G1", "G2"])

    def test_partial_response_is_reported_incomplete(self):
        grades = judge.validate({"items": [{"id": "C1", "verdict": "met"}], "reader": []}, RUBRIC_ITEMS, 2)
        verdicts = {i["id"]: i["verdict"] for i in grades["items"]}
        self.assertEqual(verdicts, {"C1": "met", "C2": "ungraded", "N1": "ungraded"})
        self.assertFalse(grades["complete"])
        self.assertIn("ungraded item C2", grades["validation_problems"])
        self.assertEqual([g["verdict"] for g in grades["reader"]], ["ungraded", "ungraded"])

    def test_unknown_duplicate_and_invalid_entries_are_flagged(self):
        grades = judge.validate({
            "items": [{"id": "C1", "verdict": "met"}, {"id": "C1", "verdict": "missed"},
                      {"id": "X9", "verdict": "met"}, {"id": "C2", "verdict": "great"},
                      {"id": "N1", "verdict": "met"}],
            "reader": [{"q": 1, "verdict": "correct"}, {"q": 1, "verdict": "wrong"}, {"q": 7, "verdict": "correct"}],
        }, RUBRIC_ITEMS, 1)
        problems = grades["validation_problems"]
        for expected in ("duplicate item C1", "unexpected item 'X9'", "invalid verdict 'great' for C2",
                         "invalid verdict 'met' for N1", "duplicate reader question 1",
                         "unexpected reader question 7"):
            self.assertIn(expected, problems)
        self.assertEqual({i["id"]: i["verdict"] for i in grades["items"]},
                         {"C1": "met", "C2": "invalid", "N1": "invalid"})

    def test_complete_valid_response_passes(self):
        grades = judge.validate({
            "items": [{"id": "C1", "verdict": "met"}, {"id": "C2", "verdict": "missed"},
                      {"id": "N1", "verdict": "avoided"}],
            "reader": [{"q": 1, "verdict": "partial"}],
        }, RUBRIC_ITEMS, 1)
        self.assertTrue(grades["complete"])

    def test_quote_must_come_from_a_named_existing_artifact(self):
        artifacts = {"spec": "An order would exceed the limit and is held.", "design": "Release API."}
        grades = judge.verify({"items": [
            {"id": "C1", "verdict": "met", "artifact": "nonexistent", "quote": "An order would exceed the limit"},
            {"id": "C2", "verdict": "met", "artifact": "design", "quote": "An order would exceed the limit"},
            {"id": "C3", "verdict": "met", "artifact": "spec", "quote": "An order would exceed the limit"},
        ]}, artifacts)
        self.assertEqual([i["verdict"] for i in grades["items"]], ["unsupported", "unsupported", "met"])


class ScriptedAgent:
    """Runs a per-stage action against the workspace; failing stages return exit 1."""

    name = "scripted"

    def __init__(self, actions, fail=()):
        self.actions, self.fail = actions, set(fail)

    def run(self, prompt, workspace, log_dir, timeout_s):
        stage = next(s for s in self.actions if f"`{run_eval.STAGES[s]['skill']}`" in prompt
                     and (s != "revise" or "Revise" in prompt) and (s != "spec" or "Revise" not in prompt))
        self.actions[stage](Path(workspace))
        return AgentResult(exit_code=1 if stage in self.fail else 0, duration_s=0.0)


def write_spec(ws: Path) -> None:
    (ws / "docs/ai-sdlc/01-specs/2026-10-12-credit-hold.md").write_text(SPEC)


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.run_dir = Path(self.tmp.name) / "run"
        self.workspace = self.run_dir / "workspace"
        self.run_dir.mkdir()
        run_eval.fresh_workspace(self.workspace, run_eval.REPO_ROOT)
        self.scenario_dir = run_eval.SCENARIOS / "order-approvals"

    def tearDown(self):
        self.tmp.cleanup()

    def run_chain(self, agent, stages):
        run = {"run_id": "r", "scenario": "order-approvals", "agent": "scripted", "model": None,
               "date": "2026-10-12", "requested_stages": stages, "stages": []}
        run_eval.run_stages(run, self.workspace, self.run_dir, agent, self.scenario_dir, timeout_s=5)
        return run

    def test_failed_stage_stops_chain_and_is_not_complete(self):
        agent = ScriptedAgent({"spec": write_spec, "revise": lambda ws: None, "design": lambda ws: None},
                              fail={"revise"})
        run = self.run_chain(agent, ["spec", "revise", "design"])
        by_name = {s["name"]: s for s in run["stages"]}
        self.assertEqual(by_name["revise"]["status"], "failed")
        self.assertEqual(by_name["design"]["skipped"], "an earlier stage failed")
        self.assertEqual(run["status"], "failed")
        self.assertEqual(run_eval.stages_completed(self.workspace), ["spec"])

    def test_scope_catches_reverted_and_ignored_file_edits(self):
        api = self.workspace / "orderdesk/api.py"
        skill = self.workspace / ".claude/skills/ai-sdlc-spec-author/SKILL.md"
        original_api = api.read_text()

        def spec_stage(ws):
            write_spec(ws)
            api.write_text(original_api + "\n# tampered\n")
            skill.write_text(skill.read_text() + "\nextra rule\n")

        def revise_stage(ws):
            api.write_text(original_api)  # reverted, so the final diff looks clean

        run = self.run_chain(ScriptedAgent({"spec": spec_stage, "revise": revise_stage}), ["spec", "revise"])
        self.assertEqual(run_eval.changed_since(self.workspace, "stage/baseline"),
                         ["docs/ai-sdlc/01-specs/2026-10-12-credit-hold.md"])
        violations = {s["name"]: s["out_of_scope_changes"] for s in run["stages"]}
        self.assertIn("modified orderdesk/api.py", violations["spec"])
        self.assertIn("modified .claude/skills/ai-sdlc-spec-author/SKILL.md", violations["spec"])
        self.assertIn("modified orderdesk/api.py", violations["revise"])
        scope = checks.check_scope([], {k: v for k, v in violations.items() if v})[0]
        self.assertFalse(scope["passed"])

    def test_from_with_igniteforge_ref_is_rejected(self):
        with self.assertRaises(SystemExit) as raised:
            run_eval.main(["quality", "--scenario", "order-approvals", "--from", f"{self.run_dir}@spec",
                           "--igniteforge-ref", "HEAD", "--no-judge"])
        self.assertIn("omit --igniteforge-ref", str(raised.exception))


class ComparisonTests(unittest.TestCase):
    def make_run(self, root, name, run_overrides=None, checks_list=None, scored=True):
        run_dir = root / name
        run_dir.mkdir()
        run = {"run_id": name, "scenario": "s", "agent": "claude", "model": "m", "stages": [],
               "requested_stages": ["spec"], "origin": "fresh", "status": "complete",
               "skills_fingerprint": "aaa", "scenario_fingerprint": "sss"}
        run.update(run_overrides or {})
        (run_dir / "run.json").write_text(json.dumps(run))
        if scored:
            (run_dir / "checks.json").write_text(json.dumps(
                {"checks": checks_list or [], "scoring": {"fingerprint": "f1"}}))
        return run_dir

    def test_different_experiments_are_not_merged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dirs = [
                self.make_run(root, "a"),
                self.make_run(root, "b", {"skills_fingerprint": "bbb"}),
                self.make_run(root, "c", {"requested_stages": ["spec", "revise"]}),
                self.make_run(root, "d", {"origin": "x@spec"}),
                self.make_run(root, "e", {"scenario_fingerprint": "ttt"}),
            ]
            self.assertEqual(report.compare(dirs).count("\n## s ("), 5)

    def test_duplicate_paths_count_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = self.make_run(Path(tmp), "a")
            self.assertIn("(1 runs)", report.compare([a, a, Path(str(a) + "/")]))

    def test_mixed_scoring_versions_are_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = self.make_run(root, "a")
            b = self.make_run(root, "b")
            (b / "checks.json").write_text(json.dumps({"checks": [], "scoring": {"fingerprint": "f2"}}))
            text = report.compare([a, b])
        self.assertIn("(2 runs)", text)
        self.assertIn("Mixed scoring or judge versions", text)

    def test_failed_and_unscored_attempts_stay_in_denominators(self):
        ok = [{"name": "spec.required_headings", "passed": True, "detail": ""}]
        missing_spec = [{"name": "spec.exists", "passed": False, "detail": "no spec"}]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dirs = [
                self.make_run(root, "a", checks_list=ok),
                self.make_run(root, "b", {"status": "incomplete"}, checks_list=missing_spec),
                self.make_run(root, "c", {"status": "failed"}, scored=False),
            ]
            text = report.compare(dirs)
        self.assertIn("| spec.required_headings | 1/3 | 0 | 0 | 2 |", text)
        self.assertIn("complete 1, failed 1, incomplete 1, unscored 1", text)


class BusinessSectionTests(unittest.TestCase):
    def test_business_section_below_technical_is_still_checked(self):
        moved = SPEC.replace("## Artifact Plan", "## Assumptions\n\n- Cites `orderdesk/api.py`.\n\n## Artifact Plan")
        self.assertIn("orderdesk/api.py", checks.business_layer(moved))
        self.assertEqual(checks.business_sections_after_technical(moved), ["Assumptions"])
        self.assertEqual(checks.business_sections_after_technical(SPEC), [])


if __name__ == "__main__":
    unittest.main()
