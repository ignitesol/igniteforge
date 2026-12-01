#!/usr/bin/env python3
"""Run AI SDLC skills headlessly against the OrderDesk fixture and score the documents.

Two kinds of eval:
  smoke    one end-to-end run: does every stage run and leave a usable document set? Pass/fail.
  quality  repeated runs scored on every check plus the LLM judge: how good are the documents?

Utilities:
  score    re-run checks (and optionally the judge) on an existing run, in its own mode
  compare  summarize many runs: consistency per check and rubric item
"""

import argparse
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional

EVALS_DIR = Path(__file__).resolve().parent
REPO_ROOT = EVALS_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evals import checks, judge, report  # noqa: E402
from evals.agents import make_agent  # noqa: E402
from evals.stages import ORDER, SKILLS, STAGES, build_prompt  # noqa: E402

FIXTURE = EVALS_DIR / "fixture" / "orderdesk"
SCENARIOS = EVALS_DIR / "scenarios"
DEFAULT_RESULTS = EVALS_DIR / "results"
DEFAULT_CONFIG = EVALS_DIR / "config.json"
# The smoke eval uses the cheapest scenario; its request asks for every document, so each
# document-producing stage still runs. It has no stakeholder answers, so revision is skipped.
SMOKE_SCENARIO = "small-empty-export"


def load_config(path: str) -> Dict:
    """Model defaults; a null model means the agent CLI's own default."""
    return json.loads(Path(path).read_text())


# ---------------------------------------------------------------- git helpers


def git(workspace: Path, *args: str, check: bool = True) -> str:
    proc = subprocess.run(["git", *args], cwd=workspace, capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout


def checkpoint(workspace: Path, name: str) -> None:
    git(workspace, "add", "-A")
    git(workspace, "commit", "-q", "--allow-empty", "-m", f"stage: {name}")
    git(workspace, "tag", "-f", f"stage/{name}")


def stages_completed(workspace: Path) -> List[str]:
    """Successful stages in the current history, including ones run before a --from restart."""
    tags = git(workspace, "tag", "--merged", "HEAD", "-l", "stage/*").split()
    return [t.split("/", 1)[1] for t in tags if t != "stage/baseline"]


def checkpoint_failed(workspace: Path, name: str) -> None:
    """Keep a failed stage's output for inspection without marking the stage complete."""
    git(workspace, "add", "-A")
    git(workspace, "commit", "-q", "--allow-empty", "-m", f"failed stage: {name}")
    git(workspace, "tag", "-f", f"failed/{name}")


def changed_since(workspace: Path, tag: str) -> List[str]:
    return [line for line in git(workspace, "diff", "--name-only", f"{tag}..HEAD").splitlines() if line]


# ---------------------------------------------------------------- workspace setup


def igniteforge_source(ref: Optional[str], tmp: Path) -> Path:
    """The working tree, or a clean export of `ref` that leaves the repository untouched."""
    if not ref:
        return REPO_ROOT
    archive = tmp / "igniteforge.tar"
    subprocess.run(["git", "archive", "--format=tar", "-o", str(archive), ref], cwd=REPO_ROOT, check=True)
    source = tmp / "igniteforge"
    source.mkdir()
    with tarfile.open(archive) as tar:
        tar.extractall(source, filter="data")
    return source


def fresh_workspace(workspace: Path, source: Path) -> None:
    shutil.copytree(FIXTURE, workspace, ignore=shutil.ignore_patterns("__pycache__"))
    git(workspace, "init", "-q")
    git(workspace, "config", "user.name", "Eval Runner")
    git(workspace, "config", "user.email", "eval-runner@example.invalid")
    proc = subprocess.run(
        [sys.executable, str(source / "setup_ai_tooling.py"), "init", "--target", str(workspace),
         "--skills", ",".join(SKILLS), "--style", "minimal", "--no-color"],
        capture_output=True, text=True, stdin=subprocess.DEVNULL,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"scaffold failed: {proc.stdout[-500:]} {proc.stderr[-500:]}")
    checkpoint(workspace, "baseline")


def restore_workspace(workspace: Path, source_run: Path, stage: str) -> None:
    shutil.copytree(source_run / "workspace", workspace, symlinks=True)
    git(workspace, "reset", "-q", "--hard", f"stage/{stage}")
    git(workspace, "clean", "-qfd")
    # Tags for later stages would otherwise make them look complete.
    later = git(workspace, "tag", "--no-merged", "HEAD").split()
    if later:
        git(workspace, "tag", "-d", *later)


def skills_fingerprint(workspace: Path) -> str:
    """Content fingerprint of the installed skills, agent instructions, and doc templates."""
    roots = [".claude/skills", ".codex/skills", ".github/skills", "docs/ai-sdlc/templates"]
    files = [p for r in roots for p in (workspace / r).rglob("*") if p.is_file()]
    files += [p for p in (workspace / ".claude/CLAUDE.md",) if p.is_file()]
    return checks.digest(files, workspace)


def igniteforge_provenance(ref: Optional[str]) -> Dict:
    commit = subprocess.run(["git", "rev-parse", ref or "HEAD"], cwd=REPO_ROOT,
                            capture_output=True, text=True).stdout.strip()
    info = {"igniteforge_ref": ref or "working-tree", "igniteforge_commit": commit}
    if not ref:
        status = subprocess.run(["git", "status", "--porcelain", "--", "templates", "setup_ai_tooling.py"],
                                cwd=REPO_ROOT, capture_output=True, text=True).stdout
        info["igniteforge_uncommitted_changes"] = bool(status.strip())
    return info


def snapshot_scenario(scenario: str, run_dir: Path) -> str:
    """Copy the scenario into the run so later edits cannot change what it was scored against."""
    target = run_dir / "scenario"
    shutil.copytree(SCENARIOS / scenario, target)
    return checks.digest([p for p in target.rglob("*") if p.is_file()], target)


def scenario_file(run_dir: Path, scenario: str, name: str) -> Path:
    snapshot = run_dir / "scenario" / name
    return snapshot if snapshot.exists() else SCENARIOS / scenario / name


# ---------------------------------------------------------------- stages


def spec_path(workspace: Path) -> Optional[Path]:
    docs = checks.stage_documents(workspace, "01-specs")
    return max(docs, key=lambda p: p.stat().st_mtime) if docs else None


def run_stages(run: Dict, workspace: Path, run_dir: Path, agent, scenario_dir: Path, timeout_s: int) -> None:
    request = (scenario_dir / "request.md").read_text()
    answers_file = scenario_dir / "answers.md"
    answers = answers_file.read_text() if answers_file.exists() else ""
    previous_tag = run.get("start_tag", "stage/baseline")
    failed = False

    for stage in run["requested_stages"]:
        record: Dict = {"name": stage}
        spec = spec_path(workspace)
        gate = STAGES[stage]["gate"]
        if failed:
            record["skipped"] = "an earlier stage failed"
        elif stage == "revise" and not answers:
            record["skipped"] = "no answers.md for this scenario"
        elif stage != "spec" and spec is None:
            record["skipped"] = "no spec to work from"
        elif gate:
            decision = checks.extract_artifact_plan(spec.read_text()).get(gate, ("missing", ""))[0]
            if decision != "required":
                record["skipped"] = f"Artifact Plan marks {gate} as {decision}"
        if "skipped" in record:
            run["stages"].append(record)
            continue

        prompt = build_prompt(
            stage, date=run["date"], request=request, answers=answers,
            spec_path=str(spec.relative_to(workspace)) if spec else "",
        )
        stage_dir = run_dir / "stages" / stage
        stage_dir.mkdir(parents=True, exist_ok=True)
        (stage_dir / "prompt.txt").write_text(prompt)
        print(f"  [{stage}] running {agent.name} ...", flush=True)
        protected = checks.fingerprint_files(workspace)
        head = git(workspace, "rev-parse", "HEAD").strip()
        result = agent.run(prompt, workspace, stage_dir, timeout_s)
        record["out_of_scope_changes"] = checks.fingerprint_changes(protected, checks.fingerprint_files(workspace))
        record.update(result.to_dict())
        record.pop("final_message", None)
        (stage_dir / "final_message.txt").write_text(result.final_message)
        if result.exit_code != 0 or result.timed_out:
            record["status"] = "failed"
            failed = True
            checkpoint_failed(workspace, stage)
        else:
            record["status"] = "ok"
            checkpoint(workspace, stage)
        record["changed_files"] = changed_since(workspace, head)
        previous_tag = f"stage/{stage}"
        run["stages"].append(record)
        print(f"  [{stage}] {record['status']}: exit {result.exit_code} in {result.duration_s}s", flush=True)
    run["status"] = "failed" if failed else ("complete" if spec_path(workspace) else "incomplete")


# ---------------------------------------------------------------- scoring


def collect_artifacts(workspace: Path) -> Dict[str, str]:
    artifacts: Dict[str, str] = {}
    spec = spec_path(workspace)
    if spec is None:
        return artifacts
    rel = str(spec.relative_to(workspace))
    if "revise" in stages_completed(workspace):
        initial = git(workspace, "show", f"stage/spec:{rel}", check=False)
        if initial:
            artifacts["spec_initial"] = initial
    artifacts["spec"] = spec.read_text()
    for name, folder in (("design", "02-designs"), ("tasks", "03-tasks"), ("test_plan", "04-test-plans")):
        docs = checks.stage_documents(workspace, folder)
        if docs:
            artifacts[name] = docs[-1].read_text()
    return artifacts


def score(run_dir: Path, rubric: Dict, run: Optional[Dict] = None) -> Dict:
    """Run every check; a smoke run then keeps only checks.SMOKE_CHECKS and reports no sizes."""
    workspace = run_dir / "workspace"
    run = run or {}
    mode = run.get("mode", "quality")
    scoring = {"version": checks.SCORING_VERSION, "mode": mode,
               "fingerprint": checks.digest([EVALS_DIR / "checks.py"], EVALS_DIR)}
    stages_run = stages_completed(workspace)
    artifacts = collect_artifacts(workspace)
    results: List[Dict] = checks.check_stages(run.get("stages", []))
    results += checks.check_stage_ownership(run.get("stages", []))
    spec = spec_path(workspace)
    if "spec" not in artifacts:
        results.append({"name": "spec.exists", "passed": False, "detail": "no spec in docs/ai-sdlc/01-specs"})
        return {"checks": results, "sizes": {}, "artifacts": [], "scoring": scoring}
    results.append({"name": "spec.exists", "passed": True, "detail": str(spec.relative_to(workspace))})

    initial = artifacts.get("spec_initial", artifacts["spec"])
    results += checks.check_spec(initial, rubric)
    if "spec_initial" in artifacts:
        final_rubric = dict(rubric, expect_decisions=None)
        results += [dict(r, name="final_" + r["name"])
                    for r in checks.check_spec(artifacts["spec"], final_rubric, check_order=False)]
        results += checks.check_revision(artifacts["spec_initial"], artifacts["spec"])
    if "design" in artifacts:
        results += checks.check_design(artifacts["design"], artifacts["spec"], rubric)
    results += checks.check_implementation_ready(workspace, spec)
    if "test_plan" in artifacts:
        results += checks.check_test_plan(artifacts["test_plan"], artifacts["spec"], artifacts.get("design", ""))
    results += checks.check_plan_respected(workspace, artifacts["spec"], stages_run)
    stage_violations = {s["name"]: s["out_of_scope_changes"]
                        for s in run.get("stages", []) if s.get("out_of_scope_changes")}
    results += checks.check_scope(changed_since(workspace, "stage/baseline"), stage_violations)

    if mode == "smoke":
        # The final spec's plan is what later stages and implementation follow; the rubric
        # match confirms it asked for every document the smoke scenario requests.
        plan_checks = checks.check_artifact_plan(artifacts["spec"], rubric.get("allowed_artifact_plan", {}))
        plan_names = {c["name"] for c in plan_checks}
        results = [r for r in results if r["name"] in checks.SMOKE_CHECKS and r["name"] not in plan_names]
        results += plan_checks
        sizes: Dict = {}
    else:
        sizes = checks.size_metrics(artifacts["spec"], artifacts.get("design", ""))
        if "spec_initial" in artifacts:
            sizes["initial_spec_words"] = checks.size_metrics(artifacts["spec_initial"])["spec_words"]
    doc_paths = sorted(
        str(p.relative_to(run_dir))
        for folder in ("01-specs", "02-designs", "03-tasks", "04-test-plans")
        for p in checks.stage_documents(workspace, folder)
    )
    return {"checks": results, "sizes": sizes, "artifacts": doc_paths, "scoring": scoring}


def backfill_legacy(run: Dict, run_dir: Path) -> Dict:
    """Derive provenance missing from runs recorded before it existed, and say so."""
    workspace = run_dir / "workspace"
    added = []
    if "skills_fingerprint" not in run and workspace.is_dir():
        run["skills_fingerprint"] = skills_fingerprint(workspace)
        added.append("skills_fingerprint")
    if "status" not in run:
        failed = any(s.get("exit_code") not in (None, 0) or s.get("timed_out") for s in run.get("stages", []))
        run["status"] = "failed" if failed else ("complete" if spec_path(workspace) else "incomplete")
        added.append("status")
    if "origin" not in run:
        run["origin"] = "fresh" if not run.get("from") else run["from"]
        added.append("origin")
    if added:
        run["backfilled"] = sorted(set(run.get("backfilled", [])) | set(added))
        (run_dir / "run.json").write_text(json.dumps(run, indent=2) + "\n")
    return run


def score_and_report(run_dir: Path, with_judge: bool, judge_model: str, timeout_s: int) -> List[str]:
    """Score one run in its recorded mode; returns the names of failed checks."""
    run = backfill_legacy(json.loads((run_dir / "run.json").read_text()), run_dir)
    rubric = json.loads(scenario_file(run_dir, run["scenario"], "rubric.json").read_text())
    scored = score(run_dir, rubric, run)
    (run_dir / "checks.json").write_text(json.dumps(scored, indent=2) + "\n")

    grades: Dict = {}
    judge_path = run_dir / "judge.json"
    if with_judge and run.get("mode", "quality") == "quality":
        artifacts = collect_artifacts(run_dir / "workspace")
        if "spec" in artifacts:
            print("  [judge] grading ...", flush=True)
            try:
                grades = judge.judge_run(artifacts, rubric, model=judge_model, timeout_s=timeout_s)
            except (RuntimeError, ValueError, json.JSONDecodeError, subprocess.TimeoutExpired) as exc:
                grades = {"error": str(exc), "items": [], "reader": [], "model": judge_model,
                          "complete": False, "validation_problems": [f"judge error: {exc}"]}
            grades["judge_fingerprint"] = checks.digest([EVALS_DIR / "judge.py"], EVALS_DIR)
            judge_path.write_text(json.dumps(grades, indent=2) + "\n")
    elif judge_path.exists():
        grades = json.loads(judge_path.read_text())

    (run_dir / "report.md").write_text(report.render_run(run, scored, grades))
    failed = [c["name"] for c in scored["checks"] if c["passed"] is False]
    print(f"  report: {run_dir / 'report.md'}  ({len(failed)} failed checks{': ' + ', '.join(failed) if failed else ''})")
    return failed


# ---------------------------------------------------------------- commands


def cmd_run(args) -> int:
    """Shared by `smoke` and `quality`; the smoke parser fixes one run, no judge and no --from."""
    mode = args.mode
    scenario_dir = SCENARIOS / args.scenario
    if not (scenario_dir / "rubric.json").exists():
        sys.exit(f"unknown scenario {args.scenario!r}; available: {sorted(p.name for p in SCENARIOS.iterdir())}")
    stages = [s.strip() for s in args.stages.split(",") if s.strip()]
    unknown = [s for s in stages if s not in STAGES]
    if unknown:
        sys.exit(f"unknown stage(s) {unknown}; choose from {ORDER}")
    source_run, source_stage = None, None
    if args.from_checkpoint:
        source, _, source_stage = args.from_checkpoint.partition("@")
        source_run = Path(source).resolve()
        if not source_stage:
            sys.exit("--from expects <run-dir>@<stage>")
        if args.igniteforge_ref:
            sys.exit("--from reuses the source run's installed skills; omit --igniteforge-ref")
        source_info = json.loads((source_run / "run.json").read_text())

    config = load_config(args.config)
    model = args.model or config["agents"].get(args.agent, {}).get("model")
    judge_model = args.judge_model or config["judge"]["model"]
    agent = make_agent(args.agent, model)
    results_dir = Path(args.results_dir).resolve()
    provenance = igniteforge_provenance(args.igniteforge_ref)
    with tempfile.TemporaryDirectory() as tmp:
        source = igniteforge_source(args.igniteforge_ref, Path(tmp))
        for index in range(1, args.runs + 1):
            run_id = f"{datetime.now():%Y%m%d-%H%M%S}-{mode}-{args.scenario}-{args.agent}-r{index}"
            run_dir = results_dir / run_id
            workspace = run_dir / "workspace"
            run_dir.mkdir(parents=True)
            print(f"{mode} run {run_id}", flush=True)
            run = {
                "run_id": run_id, "mode": mode, "scenario": args.scenario, "agent": args.agent, "model": model,
                "date": date.today().isoformat(), "requested_stages": stages, "stages": [],
                "from": args.from_checkpoint,
                "scenario_fingerprint": snapshot_scenario(args.scenario, run_dir),
            }
            if source_run:
                restore_workspace(workspace, source_run, source_stage)
                run["start_tag"] = f"stage/{source_stage}"
                run["origin"] = f"{source_info['run_id']}@{source_stage}"
                run["lineage"] = source_info.get("lineage", [source_info["run_id"]]) + [run_id]
                for key in ("igniteforge_ref", "igniteforge_commit", "igniteforge_uncommitted_changes"):
                    if key in source_info:
                        run[key] = source_info[key]
            else:
                fresh_workspace(workspace, source)
                run.update(provenance)
                run["origin"] = "fresh"
                run["lineage"] = [run_id]
            run["skills_fingerprint"] = skills_fingerprint(workspace)
            try:
                run_stages(run, workspace, run_dir, agent, run_dir / "scenario", args.timeout)
            finally:
                (run_dir / "run.json").write_text(json.dumps(run, indent=2) + "\n")
            failed = score_and_report(run_dir, not args.no_judge, judge_model, args.timeout)
            if mode == "smoke":
                print("SMOKE " + ("FAILED: " + ", ".join(failed) if failed else "PASSED"), flush=True)
                return 1 if failed else 0
    return 0


def cmd_score(args) -> int:
    for run_dir in args.run_dirs:
        print(f"score {run_dir}")
        score_and_report(Path(run_dir).resolve(), args.judge,
                         args.judge_model or load_config(args.config)["judge"]["model"], args.timeout)
    return 0


def cmd_compare(args) -> int:
    text = report.compare([Path(p).resolve() for p in args.run_dirs])
    if args.output:
        Path(args.output).write_text(text)
    print(text)
    return 0


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(cmd) -> None:
        cmd.add_argument("--agent", default="claude", choices=["claude", "codex"])
        cmd.add_argument("--model", default=None, help="Agent model; overrides config.json.")
        cmd.add_argument("--igniteforge-ref", default=None, help="Git ref to scaffold skills from (default: working tree).")
        cmd.add_argument("--timeout", type=int, default=1200, help="Seconds per agent stage or judge call.")
        cmd.add_argument("--config", default=str(DEFAULT_CONFIG), help="Model defaults (JSON).")
        cmd.add_argument("--results-dir", default=str(DEFAULT_RESULTS))

    smoke = sub.add_parser("smoke", help="One end-to-end run of every stage; pass/fail, no judge.")
    smoke.add_argument("--scenario", default=SMOKE_SCENARIO)
    add_common(smoke)
    smoke.set_defaults(func=cmd_run, mode="smoke", stages=",".join(ORDER), runs=1,
                       from_checkpoint=None, no_judge=True, judge_model=None)

    quality = sub.add_parser("quality", help="Repeated runs scored on every check plus the LLM judge.")
    quality.add_argument("--scenario", required=True)
    quality.add_argument("--stages", default=",".join(ORDER), help=f"Comma-separated subset of {ORDER}.")
    quality.add_argument("--runs", type=int, default=3, help="Runs per scenario; quality varies between runs.")
    quality.add_argument("--from", dest="from_checkpoint", metavar="RUN_DIR@STAGE",
                         help="Start from a previous run's checkpoint instead of a fresh fixture.")
    quality.add_argument("--no-judge", action="store_true")
    quality.add_argument("--judge-model", default=None, help="Judge model; overrides config.json.")
    add_common(quality)
    quality.set_defaults(func=cmd_run, mode="quality")

    rescore = sub.add_parser("score", help="Re-score existing runs.")
    rescore.add_argument("run_dirs", nargs="+")
    rescore.add_argument("--judge", action="store_true", help="Also re-run the LLM judge.")
    rescore.add_argument("--judge-model", default=None, help="Judge model; overrides config.json.")
    rescore.add_argument("--config", default=str(DEFAULT_CONFIG), help="Model defaults (JSON).")
    rescore.add_argument("--timeout", type=int, default=900)
    rescore.set_defaults(func=cmd_score)

    comp = sub.add_parser("compare", help="Compare runs grouped by scenario, agent and ref.")
    comp.add_argument("run_dirs", nargs="+")
    comp.add_argument("--output", default=None)
    comp.set_defaults(func=cmd_compare)
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
