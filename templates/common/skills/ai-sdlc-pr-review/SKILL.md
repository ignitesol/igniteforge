---
name: ai-sdlc-pr-review
description: Perform a structured PR review and record findings in `docs/ai-sdlc/05-reviews/`, focusing on regressions, risks, and missing validation.
---

# AI SDLC PR Review

## Locate the AI SDLC workspace

- Read `.ai-tooling.local.json` at the repository root. If it sets `workspace_root`, resolve that path against the repository root (`~` is the home directory); that folder is the AI SDLC workspace. Otherwise the workspace is the repository root.
- Every `.ai-dev/`, `docs/ai-sdlc/`, `DESIGN.md`, and `tools/validate_ai_sdlc_artifacts.py` path in this skill is relative to the workspace. Source code, tests, and Git operations always stay in the repository.
- Repository paths inside `.ai-dev/ai-sdlc.local.json` are relative to the workspace.
- If the workspace has neither `docs/ai-sdlc/` nor `.ai-dev/`, do not create them. Tell the user the AI SDLC workspace was not found and ask them to run `igniteforge init`, adding `--workspace DIR` when the project keeps these files outside the repository.

## When to use

Use when reviewing implementation changes for a feature that already has SDLC artifacts.

## Reconciliation scope pattern

Scope widens by lifecycle phase. As a review stage, this skill is drift-detection only: it should document mismatches and follow-up actions, not directly rewrite upstream artifacts unless explicitly requested.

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

- Before reviewing, inspect `.ai-dev/ai-sdlc.json` when it exists; it is checked-in system metadata containing only logical participants.
- Read optional machine-local paths from `.ai-dev/ai-sdlc.local.json` when present, and create or update review artifacts only in the current AI SDLC workspace unless the user explicitly asks otherwise.
- Use local paths only for optional cross-repo regression inspection; missing local paths should produce explicit assumptions or questions, not block current-repo review.
- When cross-repo context matters, include a compact `System Context` section naming affected participants, reviewed contracts, unresolved external risks, and follow-up owners.

## DESIGN.md Consumption

- When changed code affects UI rendering, shared components, themes, or design tokens, read workspace-root `DESIGN.md` when it exists. Treat exact tokens as normative and Markdown as repository-wide rationale.
- Compare implementation with both `DESIGN.md` and approved feature UX. Record violations, undocumented exceptions, and implementation drift as findings with user impact and evidence.
- Do not edit `DESIGN.md` during PR review. Assign approved repository-wide follow-up changes to `ai-sdlc-ui-design-system-initializer`.

## Artifact Plan routing

Choose the output destination before following the workflow below, using the spec's `05-reviews/` row:

- `required`: create or update the separate review note at the stage path.
- `inline`: write or consume the stage's guidance at the linked section. Use only the relevant template content; later instructions to write a stage file do not apply. Finish without creating a separate review note.
- `not-needed`: do not create feature-specific stage guidance or a separate file. If the user requested analysis or review, return it in chat; the plan does not cancel the requested analysis.
- `defer`: report the trigger and do not create a stage file until the trigger is reached and the plan is reconciled.

An explicit request to write a separate artifact can change this choice; reconcile the spec's `Artifact Plan` before creating that file. Preserve existing guidance and links. Writing stage-specific findings at an authorized inline destination does not authorize changes to surrounding requirements. Review and release stages still need explicit authorization to change upstream intent or artifact decisions; otherwise report proposed changes in chat and do not create a conflicting file.

## Workflow

1. Read the spec/UX design/technical design/task/test-plan artifacts first, including the spec's `Artifact Plan`. If the changed scope affects UI, also read workspace-root `DESIGN.md` when it exists.
2. Follow Artifact Plan routing above. When `inline`, use the linked destination; do not create a separate stage file. For `not-needed` or an unresolved `defer`, perform any requested analysis in chat and finish without writing stage artifacts.
3. Compare code changes against the spec's business rules (`AC-n`), the design's technical criteria (`TC-n`), UX handoff intent, applicable `DESIGN.md` rules, and technical design intent.
4. Prioritize findings by severity and user impact.
5. Use `docs/ai-sdlc/templates/review-note-template.md` as the starting structure.
6. For `required`, capture results in `docs/ai-sdlc/05-reviews/YYYY-MM-DD-<feature>-pr-review.md`; for `inline`, record findings at the linked destination.
7. List residual risks and follow-up actions.
8. Reconcile linked artifacts in the review output: if implementation has changed approach, UX behavior, constraints, or the spec's artifact-plan decision for `05-reviews/`, record exact mismatches and create follow-up actions for `01-specs/` through `04-test-plans/` with the appropriate stage skill owners.

## Review requirements

- When *creating* a document, set `author` to the git user name (run `git config user.name`); if a name is returned, append the agent display name and model in brackets, e.g., `Jane Smith [GitHub Copilot / gpt-4o]`. If no git user is configured, use only the bracketed agent identifier, e.g., `[Claude / claude-opus-4-5]`. When *updating* an existing document, leave `author` unchanged and instead append your identity to the `contributors` list if not already present.
- Populate the compact AI Metrics line near the top of the document when creating or updating it:
  - `revision`: increment by 1 each time the document is substantively updated (starts at 1 for the initial draft).
  - `artifacts_consulted`: count of distinct files, documents, and code paths read during this session to produce the output.
  - `clarification_turns`: number of back-and-forth exchanges with the user before the document was finalized in this session.
- Findings first, concise and actionable.
- Note mismatches between code and documented UX or technical design.
- For UI-affecting reviews, link workspace-root `DESIGN.md` when present and note design-system violations or undocumented exceptions.
- Call out missing tests or rollback concerns.
- Require explicit follow-up items for upstream artifact updates when approach drift is confirmed; avoid direct upstream edits in PR review unless explicitly requested.
- Respect the spec's `Artifact Plan`; do not create a separate review note when the spec says `inline` or `not-needed` unless that plan is reconciled in the same pass.
