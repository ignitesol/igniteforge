---
name: ai-sdlc-implementation-planner
description: Break a spec/design into an executable task plan in `docs/ai-sdlc/03-tasks/` with sequencing and validation steps.
---

# AI SDLC Implementation Planner

## Locate the AI SDLC workspace

- Read `.ai-tooling.local.json` at the repository root. If it sets `workspace_root`, resolve that path against the repository root (`~` is the home directory); that folder is the AI SDLC workspace. Otherwise the workspace is the repository root.
- Every `.ai-dev/`, `docs/ai-sdlc/`, `DESIGN.md`, and `tools/validate_ai_sdlc_artifacts.py` path in this skill is relative to the workspace. Source code, tests, and Git operations always stay in the repository.
- Repository paths inside `.ai-dev/ai-sdlc.local.json` are relative to the workspace.
- If the workspace has neither `docs/ai-sdlc/` nor `.ai-dev/`, do not create them. Tell the user the AI SDLC workspace was not found and ask them to run `igniteforge init`, adding `--workspace DIR` when the project keeps these files outside the repository.

## When to use

Use after a spec/design exists and before starting a larger implementation.

## Reconciliation scope pattern

Scope widens by lifecycle phase. As an authoring stage, this skill may update only linked upstream artifacts (`01-specs/`, `02-designs/`) and should avoid broader document rewrites.

## Document Size and Code Excerpt Policy

- Default to brief, decision-oriented documents: 3-6 bullets per section is usually enough; expand only when risk, ambiguity, production impact, or handoff needs justify it.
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

- Before planning, inspect `.ai-dev/ai-sdlc.json` when it exists; it is checked-in system metadata containing only logical participants.
- Read optional machine-local paths from `.ai-dev/ai-sdlc.local.json` when present, and create or update task artifacts only in the current AI SDLC workspace unless the user explicitly asks otherwise.
- Use local paths only for optional dependency and sequencing inspection; missing local paths should produce explicit assumptions or questions, not block current-repo planning.
- When cross-repo context matters, include a compact `System Context` section naming relevant participants, blockers, and release-order assumptions.

## Artifact Plan routing

Choose the output destination before following the workflow below, using the spec's `03-tasks/` row:

- `required`: create or update the separate task document at the stage path.
- `inline`: write or consume the stage's guidance at the linked section. Use only the relevant template content; later instructions to write a stage file do not apply. Finish without creating a separate task document.
- `not-needed`: do not create feature-specific stage guidance or a separate file. If the user requested analysis or review, return it in chat; the plan does not cancel the requested analysis.
- `defer`: report the trigger and do not create a stage file until the trigger is reached and the plan is reconciled.

An explicit request to write a separate artifact can change this choice; reconcile the spec's `Artifact Plan` before creating that file. Preserve existing guidance and links. Writing stage-specific findings at an authorized inline destination does not authorize changes to surrounding requirements. Review and release stages still need explicit authorization to change upstream intent or artifact decisions; otherwise report proposed changes in chat and do not create a conflicting file.

## Workflow

1. If `.ai-dev/ARCHITECTURE.md`, `.ai-dev/LEGAL.md`, or `.ai-dev/SECURITY.md` exist, read them for constraints that affect task ordering or validation. These files are optional; skip this step if they are absent.
2. Read the latest spec, UX design, and technical design artifacts for the feature, including the spec's `Artifact Plan`.
3. Follow Artifact Plan routing above. When `inline`, use the linked destination; do not create a separate stage file. For `not-needed` or an unresolved `defer`, perform any requested analysis in chat and finish without writing stage artifacts.
4. Split work into small, reviewable tasks with clear outputs. Give every task a `Covers` entry referencing the relevant `AC-n` or `TC-n`, or a specific technical necessity with its rationale. Do not invent product behavior to fill a task; return business-visible choices to the spec for agreement.
5. Order tasks by dependency and risk reduction.
6. Use `docs/ai-sdlc/templates/task-breakdown-template.md` as the starting structure.
7. Assign stable task IDs and define progress tracking so progress can survive compaction, interruptions, or handoff to another engineer/agent.
8. Add validation steps and expected evidence per task (tests to write or update, test commands to run, local checks, UX/Figma handoff checks, manual verification, changed files, documentation updates, or links).
9. Write the task document so `ai-sdlc-implementer` can execute it without relying on chat-only context.
10. For `required`, write the plan to `docs/ai-sdlc/03-tasks/YYYY-MM-DD-<feature>.md`; for `inline`, update only the linked destination.
11. Make the execution handoff explicit: once implementation starts, `ai-sdlc-implementer` owns task progress, evidence, `Execution Snapshot`, and `Resume Context` updates in the live ledger.
12. Reconcile linked artifacts: if task sequencing reveals an approach change, UX handoff gap, or the spec's artifact-plan decision for `03-tasks/` is no longer correct, update `01-specs/`, `02-ux-designs/`, and `02-designs/` in the same pass, or explicitly note why no update is required.

## Output requirements

- When *creating* a document, set `author` to the git user name (run `git config user.name`); if a name is returned, append the agent display name and model in brackets, e.g., `Jane Smith [GitHub Copilot / gpt-4o]`. If no git user is configured, use only the bracketed agent identifier, e.g., `[Claude / claude-opus-4-5]`. When *updating* an existing document, leave `author` unchanged and instead append your identity to the `contributors` list if not already present.
- Populate the compact AI Metrics line near the top of the document when creating or updating it:
  - `revision`: increment by 1 each time the document is substantively updated (starts at 1 for the initial draft).
  - `artifacts_consulted`: count of distinct files, documents, and code paths read during this session to produce the output.
  - `clarification_turns`: number of back-and-forth exchanges with the user before the document was finalized in this session.
- Task sequence should be executable by another engineer/agent.
- The task document should double as a lightweight execution ledger, not just an initial plan.
- The task document should be immediately executable by `ai-sdlc-implementer` without extra chat context.
- Tasks should make testing expectations and any required `README` or developer-documentation updates explicit.
- The planner defines the ledger structure and initial handoff; `ai-sdlc-implementer` owns live ledger updates during execution.
- Call out parallelizable work and blockers.
- Include definition of done.
- Include stable task IDs, per-task progress, resume context, and validation evidence expectations.
- If `.ai-dev/` files are present, cite constraints that affect task ordering or validation.
- State linked artifact reconciliation results (updated or explicitly unchanged).
- Respect the spec's `Artifact Plan`; do not create a separate task document when the spec says `inline` or `not-needed` unless that plan is reconciled in the same pass.
