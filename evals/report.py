"""Markdown reports for one run and comparisons across runs."""

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Optional

MARK = {True: "pass", False: "**FAIL**", None: "skip"}
GOOD_VERDICTS = {"met", "avoided", "correct"}


def _cell(text) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")[:300]


def _provenance_lines(run: Dict) -> List[str]:
    commit = run.get("igniteforge_commit", "unknown")[:12]
    dirty = " + uncommitted changes" if run.get("igniteforge_uncommitted_changes") else ""
    return [
        f"- Run: `{run['run_id']}`  ·  status: **{run.get('status', 'unknown')}**  ·  model: `{run.get('model') or 'cli-default'}`",
        f"- IgniteForge: `{run.get('igniteforge_ref', 'unknown')}` at `{commit}`{dirty}  ·  skills fingerprint `{run.get('skills_fingerprint', 'unknown')}`",
        f"- Scenario fingerprint `{run.get('scenario_fingerprint', 'unknown')}`  ·  origin `{run.get('origin', run.get('from') or 'fresh')}`  ·  stages requested: {', '.join(run.get('requested_stages', []))}",
    ]


def render_run(run: Dict, scored: Dict, grades: Dict) -> str:
    lines = [f"# {run.get('mode', 'quality').capitalize()} eval: {run['scenario']} · {run['agent']}", ""] + _provenance_lines(run) + [
        "",
        "## Stages",
        "",
        "| Stage | Outcome | Duration (s) | Cost (USD) | Changed files | Out-of-scope changes |",
        "|---|---|---|---|---|---|",
    ]
    for stage in run["stages"]:
        outcome = stage.get("skipped") or (
            "timeout" if stage.get("timed_out") else f"{stage.get('status', 'ran')} (exit {stage.get('exit_code')})"
        )
        lines.append(
            f"| {stage['name']} | {_cell(outcome)} | {stage.get('duration_s', '')} | "
            f"{stage.get('cost_usd') if stage.get('cost_usd') is not None else ''} | "
            f"{_cell(', '.join(stage.get('changed_files', [])))} | "
            f"{_cell(', '.join(stage.get('out_of_scope_changes', [])))} |"
        )

    scoring = scored.get("scoring", {})
    lines += ["", "## Deterministic checks", "",
              f"Scoring version {scoring.get('version', 'unknown')}, fingerprint `{scoring.get('fingerprint', 'unknown')}`.", "",
              "| Check | Result | Detail |", "|---|---|---|"]
    for result in scored["checks"]:
        lines.append(f"| {result['name']} | {MARK[result['passed']]} | {_cell(result['detail'])} |")
    lines += ["", "Sizes: " + ", ".join(f"{k} {v}" for k, v in scored.get("sizes", {}).items())]

    if grades:
        lines += ["", "## Judge", "", f"Model: `{grades.get('model')}`. {grades.get('summary', '')}"]
        if not grades.get("complete", True):
            lines += ["", "**Incomplete grading:** " + _cell("; ".join(grades.get("validation_problems", [])))]
        lines += ["", "| Item | Verdict | Artifact | Evidence | Reason |", "|---|---|---|---|---|"]
        for item in grades.get("items", []):
            verdict = item.get("verdict")
            if "claimed_verdict" in item:
                verdict = f"{verdict} (claimed {item['claimed_verdict']})"
            lines.append(
                f"| {item.get('id')} | {verdict} | {item.get('artifact', '')} | "
                f"{_cell(item.get('quote', ''))} | {_cell(item.get('reason', ''))} |"
            )
        lines += ["", "### Business reader (spec only)", ""]
        answers = grades.get("reader_answers", [])
        for i, grade in enumerate(grades.get("reader", []), 1):
            answer = answers[i - 1] if i <= len(answers) else ""
            lines.append(f"{i}. **{grade.get('verdict')}**: {_cell(answer)}")
    else:
        lines += ["", "## Judge", "", "Not run."]

    lines += ["", "## Artifacts", ""]
    lines += [f"- `{path}`" for path in scored.get("artifacts", [])]
    return "\n".join(lines) + "\n"


def _load(run_dir: Path, name: str) -> Optional[Dict]:
    path = run_dir / name
    return json.loads(path.read_text()) if path.exists() else None


def _group_key(run: Dict, scored: Optional[Dict], grades: Optional[Dict]) -> tuple:
    """Runs are comparable only when every input that shapes the result matches."""
    return (
        ("scenario", run["scenario"]),
        ("mode", run.get("mode", "quality")),
        ("scenario fingerprint", run.get("scenario_fingerprint", "unknown")),
        ("agent", f"{run['agent']} {run.get('model') or 'cli-default'}"),
        ("skills fingerprint", run.get("skills_fingerprint", "unknown")),
        ("stages", ",".join(run.get("requested_stages", []))),
        ("origin", "fresh" if run.get("origin", "fresh") == "fresh" else run["origin"]),
        ("judge model", (grades or {}).get("model", "none")),
    )


def compare(run_dirs: List[Path]) -> str:
    groups: Dict[tuple, List[Dict]] = defaultdict(list)
    for run_dir in sorted({Path(d).resolve() for d in run_dirs}):  # overlapping globs list a run twice
        run = _load(run_dir, "run.json")
        if run is None:
            continue  # not a run directory (e.g. a comparison file)
        scored, grades = _load(run_dir, "checks.json"), _load(run_dir, "judge.json")
        groups[_group_key(run, scored, grades)].append({"run": run, "checks": scored, "judge": grades})

    lines = ["# Eval comparison", "",
             "Runs are grouped only when scenario, agent model, installed skills, stages, origin, "
             "and judge model all match. Counts include every attempt: failed, unscored, or "
             "ungraded attempts are shown, never dropped.", ""]
    for key, runs in sorted(groups.items()):
        n = len(runs)
        lines += [f"## {key[0][1]} ({n} runs)", ""]
        lines += [f"- {label}: `{value}`" for label, value in key[1:]]
        refs = sorted({f"{e['run'].get('igniteforge_ref', '?')}@{e['run'].get('igniteforge_commit', '?')[:12]}" for e in runs})
        lines.append(f"- IgniteForge source: {', '.join(refs)}")
        backfilled = sorted({f for e in runs for f in e["run"].get("backfilled", [])})
        if backfilled:
            lines.append(f"- Derived after the fact for older runs: {', '.join(backfilled)}")
        statuses = Counter(e["run"].get("status", "unknown") for e in runs)
        statuses["unscored"] = sum(e["checks"] is None for e in runs)
        lines.append("- Run status: " + ", ".join(f"{k} {v}" for k, v in sorted(statuses.items()) if v))
        scorings = sorted({e["checks"].get("scoring", {}).get("fingerprint", "unknown") for e in runs if e["checks"]})
        judge_prompts = sorted({e["judge"].get("judge_fingerprint", "unknown") for e in runs if e["judge"]})
        lines.append(f"- Scoring fingerprints: {', '.join(scorings) or 'none'}; judge prompt fingerprints: {', '.join(judge_prompts) or 'none'}")
        if len(scorings) > 1 or len(judge_prompts) > 1:
            lines.append("- **Mixed scoring or judge versions: re-run `score` (with `--judge`) on all runs before comparing.**")
        judged = [e for e in runs if e["judge"] is not None]
        incomplete = sum(not e["judge"].get("complete", False) for e in judged)
        lines += [f"- Judge: {len(judged)}/{n} runs graded, {incomplete} incomplete", ""]

        # Check outcomes per attempt; "absent" = the run produced no result for that check.
        outcomes: Dict[str, Counter] = defaultdict(Counter)
        for entry in runs:
            present = {c["name"]: c["passed"] for c in (entry["checks"] or {}).get("checks", [])}
            for name in present:
                outcomes[name]  # register the check name
            entry["_present"] = present
        for entry in runs:
            for name in outcomes:
                value = entry["_present"].get(name, "absent")
                outcomes[name][{True: "pass", False: "fail", None: "skip"}.get(value, value)] += 1
        lines += ["| Check | Pass | Fail | Skip | Absent |", "|---|---|---|---|---|"]
        for name, counts in sorted(outcomes.items()):
            lines.append(f"| {name} | {counts['pass']}/{n} | {counts['fail']} | {counts['skip']} | {counts['absent']} |")

        item_ids = sorted({i.get("id") for e in judged for i in e["judge"].get("items", [])})
        if item_ids:
            lines += ["", "| Rubric item | Good | Verdicts per run |", "|---|---|---|"]
            for item_id in item_ids:
                verdicts = []
                for entry in runs:
                    found = [i.get("verdict") for i in (entry["judge"] or {}).get("items", []) if i.get("id") == item_id]
                    verdicts.append(found[0] if found else ("ungraded" if entry["judge"] else "no judge"))
                good = sum(v in GOOD_VERDICTS for v in verdicts)
                lines.append(f"| {item_id} | {good}/{n} | {', '.join(verdicts)} |")
            reader = [g.get("verdict") for e in judged for g in e["judge"].get("reader", [])]
            lines.append(f"\nBusiness reader correct: {sum(v == 'correct' for v in reader)}/{len(reader)} answers across {len(judged)} graded runs")

        words = [(e["checks"] or {}).get("sizes", {}).get("spec_words") for e in runs]
        costs = [sum(s.get("cost_usd") or 0 for s in e["run"]["stages"]) for e in runs]
        lines += ["", f"Spec words per run: {words}. Agent cost per run (USD): {[round(c, 2) for c in costs]}", ""]
    return "\n".join(lines) + "\n"
