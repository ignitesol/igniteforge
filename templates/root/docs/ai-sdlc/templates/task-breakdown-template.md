---
feature: <feature-name>
stage: tasks
date: YYYY-MM-DD
author: <name>
contributors: []
reviewers: []
related_pr: <url-or-na>
related_issue: <url-or-id>
related_spec: docs/ai-sdlc/01-specs/YYYY-MM-DD-<feature>.md
related_ux_design: <path-or-na>
related_design: docs/ai-sdlc/02-designs/YYYY-MM-DD-<feature>.md
---

# Task Breakdown: <feature>
<sub>AI Metrics: rev <code>1</code> | artifacts <code>n</code> | clarifications <code>n</code></sub>

<!-- guidance: Keep this compact AI Metrics line updated when the document changes. -->
<!-- guidance: This should be executable by a different engineer/agent without additional chat context. -->
<!-- guidance: This is the live execution ledger that `ai-sdlc-implementer` should keep current during implementation. -->

## References

- Spec: `docs/ai-sdlc/01-specs/YYYY-MM-DD-<feature>.md`
- UX Design:
  <!-- guidance: Link `docs/ai-sdlc/02-ux-designs/...` for major UI-facing work or mark N/A. -->
- Design System: `DESIGN.md | N/A - not present | N/A - no UI tasks`
  <!-- guidance: Link workspace-root DESIGN.md when any task affects UI, themes, shared components, or tokens. -->
- Design: `docs/ai-sdlc/02-designs/YYYY-MM-DD-<feature>.md`
  <!-- guidance: If no design doc exists, state "N/A (small change)". -->
- Test Plan:
  <!-- guidance: Link `docs/ai-sdlc/04-test-plans/...` when available. -->

## Execution Snapshot

- Overall progress: `not-started`
- Last updated: `YYYY-MM-DD HH:MM TZ`
- Current owner: `<name-or-agent>`
- Current focus: `<task-id or workstream>`
<!-- guidance: Keep this section current so another engineer/agent can resume after interruption or compaction. -->
<!-- guidance: `Overall progress` summarizes implementation progress for this task document. -->
<!-- guidance: Update this section whenever `ai-sdlc-implementer` changes progress, focus, or ownership. -->

## Resume Context

- Next task to pick up: `T1`
- Why this is next:
- In-progress work to preserve:
- Known blockers / waiting items:
<!-- guidance: Keep this short and operational. This is the first section a resuming agent should read. -->
<!-- guidance: Rewrite this after each meaningful implementation step so execution can continue from the document alone. -->

## Workstreams

- 
<!-- guidance: Group tasks by subsystem or concern (UX handoff, API, UI, migrations, tests, docs, rollout). -->
<!-- example: Installer mapping changes; scaffold templates; README/docs; validation. -->

## Task Ledger

| ID | Progress | Task | Covers | Depends On | Evidence / Notes |
|---|---|---|---|---|---|
| T1 | todo |  | AC-1 |  |  |
| T2 | todo |  | TC-1 | T1 |  |
| T3 | todo |  | Technical necessity: <reason> |  |  |
<!-- guidance: Covers names the relevant AC/TC IDs or an explicit technical necessity and rationale. Use only real IDs from linked artifacts; do not invent requirements. -->
<!-- guidance: Use stable task IDs so later updates can reference the same work item. -->
<!-- guidance: Progress should be one of `todo`, `in_progress`, `blocked`, or `done`. -->
<!-- guidance: `Evidence / Notes` should capture concrete proof of progress: files changed, tests run, commands used, PR links, or why the task is blocked. -->
<!-- guidance: Prefer many small tasks over a few large ones so partial progress survives interruptions cleanly. -->
<!-- guidance: `ai-sdlc-implementer` should update this table as each task starts, completes, or becomes blocked. -->
<!-- guidance: Include tasks for `README` or developer-documentation updates when behavior, setup, or workflows change. -->

## Ordered Execution Plan

1. `T1`:
2. `T2`:
3. `T3`:
<!-- guidance: Keep this as the recommended sequence for a fresh start. -->
<!-- guidance: Call out when a task is prerequisite vs. parallelizable. -->
<!-- guidance: Add or remove entries to match the Task Ledger exactly. -->
<!-- conditional: Add sub-steps inline if a task includes migration + code + cleanup. -->

## Dependencies

- 
<!-- guidance: List blocking prerequisites, approvals, feature flags, or external teams. -->
<!-- example: Data migration must run before enabling write-path changes. -->

## Validation and Evidence

- `T1`:
- `T2`:
- `T3`:
<!-- guidance: List the exact validation expected for each task: unit tests, integration tests, lint, smoke checks, manual QA, screenshots, or rollout checks. -->
<!-- guidance: Add or remove entries to match the Task Ledger exactly. -->
<!-- guidance: Update this section as validation actually runs so a later agent does not need to rediscover completed checks. -->
<!-- guidance: Validation should align with both this task plan and the linked test plan when one exists. -->
<!-- guidance: For implementation tasks, specify the tests that should be written or updated and the commands that should be run. If no automated test applies, say why. -->

## Blockers and Open Questions

- 
<!-- guidance: Record unresolved decisions, failed attempts, or dependencies on user/team input. -->
<!-- guidance: Move items out once resolved so this stays high signal. -->

## Definition of Done

- [ ] 
- [ ] 
<!-- guidance: Include code, tests, docs, and rollout readiness as applicable. -->
<!-- conditional: Add "observability added" and "rollback documented" checkboxes for production-impacting changes. -->
<!-- guidance: If setup, usage, or developer workflow changed, include a checkbox for updating `README` or equivalent project docs. -->
