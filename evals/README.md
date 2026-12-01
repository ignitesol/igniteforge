# AI SDLC skill evals

Runs the AI SDLC skills headlessly against a small known project (`fixture/orderdesk`), then scores the generated documents. The harness exists to answer one question: do real agent runs follow the skills, consistently, and do the documents serve business and developer readers?

Everything here is self-contained. Nothing outside `evals/` depends on it.

## Two kinds of eval

| | `smoke` | `quality` |
|---|---|---|
| Question | Does every stage run end to end and leave a usable document set? | How good are the documents, and how consistently? |
| Scenario | `small-empty-export`: a tiny change whose request asks for every document | `order-approvals`: a large change with roles, audit, existing data and concurrent decisions |
| Runs | One: spec, design, tasks and test plan (no revision) | Three by default, including a revision from stakeholder answers |
| Scoring | Eight pass/fail checks; exit code 1 on any failure | Every deterministic check, size and readability metrics, and the LLM judge |
| Judge | Never | Yes, unless `--no-judge` |
| Use it | After any skill, template or validator change; fast and cheap | When deciding whether a skill change made documents better |

Smoke checks: `spec.exists`, `stages.completed` (every stage ran or was skipped by the Artifact Plan), `stages.own_documents_only` (no stage writes a later stage's document, such as the spec stage writing the design), `spec.artifact_plan_complete` and `spec.artifact_plan_matches_rubric` (on the final spec; the smoke rubric requires a design, task list and test plan), `plan.respected_by_later_stages`, `chain.validator_passes` (the implementation validator from the entry an implementer would use: task ledger, else design, else spec), and `scope.docs_only`.

## How a run works

1. The fixture is copied to `results/<run>/workspace`, made a git repository, and scaffolded with this checkout's `setup_ai_tooling.py init`, or with `--igniteforge-ref <ref>` for A/B comparisons. The repository itself is never modified.
2. Each stage invokes one skill through a headless agent. After a successful stage the workspace is committed and tagged `stage/<name>`; those tags are the checkpoints. A stage that exits non-zero or times out is committed under `failed/<name>` for inspection, is never counted as complete, and stops the rest of the chain. The run's `status` is `complete`, `failed`, or `incomplete` (no spec produced).

   | Stage | Skill | Runs when |
   |---|---|---|
   | `spec` | `ai-sdlc-spec-author` | always |
   | `revise` | `ai-sdlc-spec-author` | the scenario has `answers.md` |
   | `design` | `ai-sdlc-design-author` | the spec marks `02-designs/` `required` |
   | `tasks` | `ai-sdlc-implementation-planner` | the spec marks `03-tasks/` `required` |
   | `test-plan` | `ai-sdlc-test-strategy` | the spec marks `04-test-plans/` `required` |

3. Scoring writes `checks.json`, `judge.json`, and a readable `report.md`.

Each run records what produced it, so different experiments are never compared as one:
- a snapshot of the scenario (`scenario/`, scored from the snapshot) and its fingerprint
- a fingerprint of the installed skills, agent instructions, and doc templates, plus the IgniteForge ref, resolved commit, and whether it had uncommitted changes
- the requested stages, and the origin: `fresh` or `<run>@<stage>`, with the full lineage
- the scoring version and fingerprint (in `checks.json`) and the judge prompt fingerprint (in `judge.json`)

Runs recorded before these fields existed get them derived from their workspace on the next `score`, and reports mark them as derived.

## Scoring

- **Deterministic checks** (`checks.py`, reusing `tools/validate_ai_sdlc_artifacts.py`):
  - required Summary, Current Behavior, Proposed Behavior, Acceptance Criteria, and Artifact Plan sections; AC ordering and complete `D-n` decisions
  - implementation detail leaking into the business explanation; approval-relevant exact external contracts may appear in Technical Impact
  - no code file paths anywhere in the spec, including Technical Impact and References, and at most five References
  - Artifact Plan completeness, and whether it matches the scenario's acceptable decisions
  - revision behavior: ID preservation, resolved decisions, metrics and attribution
  - design `TC-n` criteria resolving to spec ACs, and the design covering the scenario's expected technical impact areas (the spec's one-line Technical Impact has no rows to check)
  - test plan citing every criterion
  - business sections selected by heading, wherever they appear, and required to come before the technical sections
  - the implementation validator from the right entry, every stage completing, later stages respecting the plan, and only `docs/ai-sdlc/` changing. Scope is checked per stage by fingerprinting every file outside `docs/ai-sdlc/`, including ignored installed skills, so edits that a later stage reverts are still caught.
- **LLM judge** (`judge.py`): grades each rubric item and must quote evidence from a named artifact. A quote not found verbatim in that artifact, or naming an artifact that does not exist, turns the verdict into `unsupported`. The response is validated against the expected rubric IDs, allowed verdicts, and reader questions: missing items become `ungraded`, and any problem marks the grading `complete: false` with the reasons listed.
  - A separate **business reader** sees only the spec's business layer and answers the scenario's three questions.
  - Those answers are graded against golden answers.
  - Every scenario also gets two generic `must_not_invent` items: `G1`, the spec describes itself (provisional, what it does not authorize); `G2`, its business sections describe internal mechanisms such as reserved identifiers, retries or processing order.
- **Sizes and readability** (reported, never scored): spec, business-layer, design and combined words; average and longest sentence length and slash count for the business layer and the design. Long sentences and slashes signal compressed prose; only the judge's rubric items show whether requirements survived.

## Scenarios

| Scenario | Request | Traps |
|---|---|---|
| `small-empty-export` | Empty month downloads a header-only CSV; the request asks for a design, task list and test plan so the smoke run exercises every document stage | inventing decisions; claiming the 5,000-row cap changes |
| `order-approvals` | Orders over $5,000 need manager approval, over $25,000 finance approval too | no finance role exists; existing open orders; exactly $5,000; one person giving both approvals; Rejected replaces Cancelled on revision; the report's status column changes |

Each scenario has `request.md`, an optional `answers.md` (stakeholder answers for `revise`), and `rubric.json`. To add a scenario, copy one folder and edit those three files. Base every rubric fact on the fixture's README or code.

## Commands

Run from the repository root.

```bash
# Smoke: does the full chain still produce a usable document set? Exit code 1 on failure.
python3 evals/run_eval.py smoke
python3 evals/run_eval.py smoke --agent codex

# Quality: three runs per scenario with the judge, then compare
python3 evals/run_eval.py quality --scenario order-approvals
python3 evals/run_eval.py compare evals/results/*quality-order-approvals-claude*

# Quick feedback while editing a skill: one run, one stage, no judge
python3 evals/run_eval.py quality --scenario small-empty-export --stages spec --runs 1 --no-judge

# Only part of the chain: rerun design onward from an earlier run's revision checkpoint.
# The resumed run reuses that run's installed skills, so --igniteforge-ref is not allowed with --from.
python3 evals/run_eval.py quality --scenario order-approvals --from evals/results/<run>@revise --stages design,tasks,test-plan

# A/B: skills from the last commit versus the working tree
python3 evals/run_eval.py quality --scenario order-approvals --igniteforge-ref HEAD
python3 evals/run_eval.py quality --scenario order-approvals
python3 evals/run_eval.py compare evals/results/*quality-order-approvals*

# Re-score after changing checks or the rubric, in the run's own mode (add --judge to re-grade a quality run)
python3 evals/run_eval.py score evals/results/<run>
```

Models come from `config.json`. The defaults are `claude-sonnet-5-5` for the Claude agent and the judge; Codex uses its CLI default (`null`). Edit the file, or pass `--config <file>`, to change them.

Useful options:
- `--model` overrides the agent model for one invocation.
- `--judge-model` overrides the judge model.

`compare` groups runs only when scenario, mode, agent model, installed skills, stages, origin, and judge model all match. Within a group every attempt counts: checks show pass, fail, skip, and absent counts out of all runs, so failed or unscored attempts lower the numbers instead of disappearing. Ungraded rubric items count as not met. If runs in a group were scored or judged by different versions, the comparison says to re-score them first.
- `--no-judge` skips the paid judge calls.
- `--timeout` is in seconds per stage (default 1200).

## Cost, time, and isolation

- **Time and cost:** a smoke run is up to five agent stages, no judge. A quality run is the same plus two judge calls, roughly 10–25 minutes each, and defaults to three runs. Check the cost column in each report.
- **Claude permissions:** runs in print mode with `acceptEdits`, file tools, the Skill tool, and `git`/`ls` only.
- **Claude settings:** `--setting-sources project,local` skips user settings. User-level `CLAUDE.md` instructions may still apply, so note that when comparing machines.
- **Codex:** runs `codex exec` with a `workspace-write` sandbox.
- **Prompt:** the agent is told the run is non-interactive and should only edit `docs/ai-sdlc/`. Anything else is reported by `scope.docs_only`.

## Tests

```bash
python3 -m unittest discover -s evals/tests -t .
```

These are offline. They cover the checks, judge validation and quote verification, a full docs chain driven by a fake agent and a fake judge (using a real scaffold and real checkpoints), and regression cases for failed stages, restored checkpoints, scope evasion, comparison grouping, and business sections placed after technical ones.

## Not yet covered

- `implement` and `pr-review` stages
- Hidden acceptance tests per scenario to score the implemented behavior
- A real human business-reader review of `report.md`
