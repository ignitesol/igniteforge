---
name: ai-sdlc-implementer
description: Implement work from a task document, technical design, or feature spec while consulting linked spec, UX design, technical design, and test-plan artifacts and keeping execution progress current.
---

# AI SDLC Implementer

## Locate the AI SDLC workspace

- Read `.ai-tooling.local.json` at the repository root. If it sets `workspace_root`, resolve that path against the repository root (`~` is the home directory); that folder is the AI SDLC workspace. Otherwise the workspace is the repository root.
- Every `.ai-dev/`, `docs/ai-sdlc/`, `DESIGN.md`, and `tools/validate_ai_sdlc_artifacts.py` path in this skill is relative to the workspace. Source code, tests, and Git operations always stay in the repository.
- Repository paths inside `.ai-dev/ai-sdlc.local.json` are relative to the workspace.
- If the workspace has neither `docs/ai-sdlc/` nor `.ai-dev/`, do not create them. Tell the user the AI SDLC workspace was not found and ask them to run `igniteforge init`, adding `--workspace DIR` when the project keeps these files outside the repository.

## When to use

Use when implementation is ready to begin from a task document, technical design, or feature spec.

## Reconciliation scope pattern

This is an execution stage. It should update code and the execution record (task ledger or Execution Status), but it should not silently rewrite upstream intent. If implementation reveals drift in `01-specs/`, `02-ux-designs/`, `02-designs/`, or `04-test-plans/`, pause, record the mismatch, and either reconcile with the appropriate stage artifact or surface the decision to the user before continuing.

## Document Size and Code Excerpt Policy

- Default to brief, decision-oriented document updates: 3-6 bullets per section is usually enough; expand only when risk, ambiguity, production impact, or handoff needs justify it.
- Omit optional or conditional sections that do not add decision value; write `N/A - <reason>` only when an expected section would otherwise look accidentally missing.
- Reference implementation details by file path, symbol name, or short behavior summary instead of copying source code.
- Do not include complete source files, large code blocks, generated diffs, or long logs in AI SDLC artifacts.
- Use fenced code blocks only for short essential excerpts, commands, or diagrams; keep code excerpts to 12 lines or fewer and prefer inline code for identifiers and commands.

## Repository Inspection Boundaries

- Start with tracked, project-owned source, tests, configuration, CI/deployment files, and relevant documentation. Prefer `git ls-files` or equally scoped file lists when available.
- Use focused path and pattern searches; do not perform unrestricted whole-repository reads for discovery.
- Exclude dependency, vendored, generated, compiled, build, cache, and coverage content by default, including `node_modules/`, `vendor/`, `.venv/`, `dist/`, `build/`, `.next/`, `coverage/`, cache directories, bundles, and source maps.
- Treat lockfiles and generated metadata as targeted evidence only; do not load them wholesale unless directly required.
- Inspect excluded paths only for a concrete task need or finding, and record why the inspection scope expanded.

## AI SDLC System Context

- Before implementation, inspect `.ai-dev/ai-sdlc.json` when it exists; it is checked-in system metadata containing only logical participants.
- Read optional machine-local paths from `.ai-dev/ai-sdlc.local.json` when present, and update code and execution artifacts only in the current AI SDLC workspace unless the user explicitly asks otherwise.
- Use local paths only for optional dependency inspection; missing local paths should produce explicit assumptions or questions, not block current-repo implementation.
- When cross-repo context affects execution, update the execution record with relevant participants, external blockers, and coordination evidence.

## DESIGN.md Consumption

- Before implementing a task that affects UI rendering, shared components, themes, or design tokens, read workspace-root `DESIGN.md` when it exists. Treat exact tokens as normative and Markdown as repository-wide rationale.
- Apply `DESIGN.md` together with the linked feature UX artifact. If they conflict, pause the affected work, record the mismatch in the execution record, and ask for direction unless an approved artifact already resolves it explicitly.
- Do not edit `DESIGN.md` merely to legitimize implementation drift. Route approved repository-wide changes through `ai-sdlc-ui-design-system-initializer`.

## Workflow

1. If `.ai-dev/ARCHITECTURE.md`, `.ai-dev/LEGAL.md`, or `.ai-dev/SECURITY.md` exist, read them for constraints that affect implementation choices, validation, or rollout safety. These files are optional; skip this step if they are absent.
2. Choose the execution entry from the spec's `Artifact Plan`: when `03-tasks/` is `required`, use the task document; otherwise use an existing technical design, or the spec if no design exists. For task entries, read `Execution Snapshot`, `Resume Context`, `Task Ledger`, `Validation and Evidence`, and `Blockers and Open Questions`. For design entries, create or read `Execution Status`. For spec-only work expected to span sessions, create `Execution Status` at the end of the spec before coding; if a single-session change is interrupted, leave that checkpoint before handing off.
3. Before coding, inspect unresolved business, technical, and UX decisions and blockers in the execution entry and linked or inline guidance. Stop the affected work when a decision blocks its scope; unrelated open questions do not block other work. Use `[BLOCKER]` and `Blocks: implementation` (or `Blocks: coding`) for a whole-implementation blocker; use a specific scope for narrower blockers. The validator catches explicit whole-implementation blockers, not every semantic ambiguity. Read the linked spec, UX design, technical design, and test-plan artifacts linked from the execution entry before making code changes. Use the spec's `Artifact Plan` to confirm which supporting artifacts are intentionally absent, and follow every `inline` link to read its section as required guidance. A `not-needed` stage adds no feature-specific obligation. Resolve deferred UX, design, tasks, and test-plan decisions before implementation; deferred review/release stages may wait until their trigger. For a selected task that affects UI, also read workspace-root `DESIGN.md` when it exists.
4. Before coding, run `python3 <workspace>/tools/validate_ai_sdlc_artifacts.py --root <workspace> --task-doc <path> --mode implement`, replacing `--task-doc` with `--design-doc` or `--spec-doc` to match the entry. This is a hard gate for missing required documents: if validation fails, do not edit code. Instead, update the execution record with the blocker and surface the missing artifact(s) to the user.
5. Determine execution scope before coding. For design/spec entries, implement the requested scope without asking a ledger-specific question. If the user named a task ID or workstream, use that. If they explicitly ask to execute all tasks, work through all ready tasks in dependency order. When using a task ledger, if no task scope is specified, ask whether to execute one specific task or all ready tasks from the ledger.
6. When using a task ledger, before starting any selected task, check its dependencies there. Do not begin a task whose prerequisites are not marked `done`; surface the blocking dependency instead.
7. Inspect the current implementation closely before editing so the code still matches the documented assumptions well enough to proceed.
8. Implement the selected task with the spec's business rules, the design's technical criteria, UX constraints, applicable `DESIGN.md` rules, technical design constraints, test expectations, and any relevant `.ai-dev/` constraints in mind. Do not broaden scope beyond the current task unless the execution record and affected approved artifacts are reconciled first.
9. Update project documentation, including the repository `README`, when the completed task changes setup, usage, behavior, developer workflow, or any user-visible contract that the docs should describe.
10. For each implemented task, add or update automated tests that cover the changed behavior when meaningful. If no automated test is appropriate, record the reason explicitly in the execution evidence.
11. Execute the full validation plan for the task as one step: run the newly added or updated tests plus the broader validation steps called for by the execution entry and linked or inline validation guidance, including non-test checks such as lint, smoke checks, integration checks, or manual verification when required.
12. Update the execution record at completion, blockage, and handoff. For task ledgers, set task progress, record evidence, refresh `Execution Snapshot`, and rewrite `Resume Context`. Otherwise update `Execution Status` so another engineer or agent can continue from it alone.
13. If implementation exposes a mismatch with the spec, UX design, technical design, or test plan, record it in the execution record immediately and reconcile the linked artifact in the same pass only when the change is clear and still within the documented scope; otherwise stop and ask for direction.
14. When all planned work is complete, check the agreed acceptance criteria (and task `Definition of Done` when present) and leave the execution record ready for review handoff.

## Output requirements

- Maintain one execution record: the task ledger when selected, otherwise Execution Status in the design or spec. Progress edits do not authorize changes to approved intent. Spec-only work completed in one session needs no progress section; put evidence in the PR or final summary.
- When updating a task document after completing or blocking a task, increment its `revision`. Execution Status-only updates do not bump the design or spec revision; substantive intent changes still follow the authoring-stage revision rules.
- Consult the linked spec, UX design, technical design, and test plan before writing code and when uncertainty appears.
- For UI-affecting tasks, consult workspace-root `DESIGN.md` when present and record any conflict or approved shared-pattern exception in the execution evidence.
- Use the spec's `Artifact Plan` to distinguish intentionally skipped supporting docs from missing required artifacts.
- Run `<workspace>/tools/validate_ai_sdlc_artifacts.py` before coding and stop on any missing required document.
- If `.ai-dev/` files are present, cite constraints that materially shaped implementation or validation choices.
- When using a task ledger, ask whether to execute a specific task or all ready tasks when the user has not already specified scope.
- When using a task ledger, check task dependencies before execution and stop on blocked work.
- Update the project `README` or equivalent developer-facing documentation when implementation changes what users or contributors need to know.
- For each implemented task, add or update tests when appropriate, then execute the full validation plan for that task and record why any expected automated test does not apply.
- Record concrete evidence for each task: files changed, commands run, tests executed, or why the task is blocked.
- Keep task `Resume Context` or Execution Status short, current, and actionable after every meaningful implementation step.
- Do not silently implement undocumented behavior or unresolved scope changes.

## Execution Status

Use this section in the design, or at the end of a spec when spec-only work spans sessions. It records progress, not design intent.

```markdown
## Execution Status
- Baseline: `<branch@commit>`
- Done:
- Next action:
- Blockers:
- Validation: <commands/results or links>
```
