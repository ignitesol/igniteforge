---
name: ai-sdlc-release-readiness
description: Prepare rollout, monitoring, and rollback guidance in `docs/ai-sdlc/06-releases/` before shipping a change.
---

# AI SDLC Release Readiness

## Locate the AI SDLC workspace

- Read `.ai-tooling.local.json` at the repository root. If it sets `workspace_root`, resolve that path against the repository root (`~` is the home directory); that folder is the AI SDLC workspace. Otherwise the workspace is the repository root.
- Every `.ai-dev/`, `docs/ai-sdlc/`, `DESIGN.md`, and `tools/validate_ai_sdlc_artifacts.py` path in this skill is relative to the workspace. Source code, tests, and Git operations always stay in the repository.
- Repository paths inside `.ai-dev/ai-sdlc.local.json` are relative to the workspace.
- If the workspace has neither `docs/ai-sdlc/` nor `.ai-dev/`, do not create them. Tell the user the AI SDLC workspace was not found and ask them to run `igniteforge init`, adding `--workspace DIR` when the project keeps these files outside the repository.

## When to use

Use before deployment for changes with production impact, migrations, background jobs, billing/auth changes, or external integrations.

## Reconciliation scope pattern

Scope widens by lifecycle phase. As a late-stage readiness check, this skill is drift-detection first: it should document inconsistencies and follow-up actions, and requires explicit sign-off before modifying earlier-phase artifacts.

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

- Before release planning, inspect `.ai-dev/ai-sdlc.json` when it exists; it is checked-in system metadata containing only logical participants.
- Read optional machine-local paths from `.ai-dev/ai-sdlc.local.json` when present, and create or update release artifacts only in the current AI SDLC workspace unless the user explicitly asks otherwise.
- Use local paths only for optional rollout and dependency inspection; missing local paths should produce explicit assumptions or questions, not block current-repo release planning.
- When cross-repo context matters, include a compact `System Context` section naming affected participants, release ordering, compatibility windows, monitoring ownership, and rollback dependencies.

## Artifact Plan routing

Choose the output destination before following the workflow below, using the spec's `06-releases/` row:

- `required`: create or update the separate release checklist at the stage path.
- `inline`: write or consume the stage's guidance at the linked section. Use only the relevant template content; later instructions to write a stage file do not apply. Finish without creating a separate release checklist.
- `not-needed`: do not create feature-specific stage guidance or a separate file. If the user requested analysis or review, return it in chat; the plan does not cancel the requested analysis.
- `defer`: report the trigger and do not create a stage file until the trigger is reached and the plan is reconciled.

An explicit request to write a separate artifact can change this choice; reconcile the spec's `Artifact Plan` before creating that file. Preserve existing guidance and links. Writing stage-specific findings at an authorized inline destination does not authorize changes to surrounding requirements. Review and release stages still need explicit authorization to change upstream intent or artifact decisions; otherwise report proposed changes in chat and do not create a conflicting file.

## Workflow

1. Read the spec, UX design, technical design, test plan, and review notes, including the spec's `Artifact Plan`.
2. Follow Artifact Plan routing above. When `inline`, use the linked destination; do not create a separate stage file. For `not-needed` or an unresolved `defer`, perform any requested analysis in chat and finish without writing stage artifacts.
3. Identify rollout prerequisites and operational dependencies.
4. Define monitoring signals and failure thresholds.
5. Use `docs/ai-sdlc/templates/release-checklist-template.md` as the starting structure.
6. Document rollback triggers and rollback steps.
7. For `required`, write to `docs/ai-sdlc/06-releases/YYYY-MM-DD-<feature>.md`; for `inline`, update only the linked destination.
8. Reconcile linked artifacts in the release note: if release constraints expose approach changes, or the spec's artifact-plan decision for `06-releases/` is no longer correct, record exact inconsistencies and create follow-up actions for impacted docs in `01-specs/` through `05-reviews/`.

## Output requirements

- When *creating* a document, set `author` to the git user name (run `git config user.name`); if a name is returned, append the agent display name and model in brackets, e.g., `Jane Smith [GitHub Copilot / gpt-4o]`. If no git user is configured, use only the bracketed agent identifier, e.g., `[Claude / claude-opus-4-5]`. When *updating* an existing document, leave `author` unchanged and instead append your identity to the `contributors` list if not already present.
- Populate the compact AI Metrics line near the top of the document when creating or updating it:
  - `revision`: increment by 1 each time the document is substantively updated (starts at 1 for the initial draft).
  - `artifacts_consulted`: count of distinct files, documents, and code paths read during this session to produce the output.
  - `clarification_turns`: number of back-and-forth exchanges with the user before the document was finalized in this session.
- Include preconditions, rollout steps, monitoring, and rollback.
- Be explicit about irreversible steps and mitigations.
- Ensure release guidance is consistent with upstream artifacts, and require explicit sign-off before modifying earlier-phase docs during release readiness.
- Respect the spec's `Artifact Plan`; do not create a separate release checklist when the spec says `inline` or `not-needed` unless that plan is reconciled in the same pass.

## Release plan consistency

If the work introduces a migration, data change, coordination, or rollback concern while `06-releases/` is `not-needed`, flag the mismatch and, with the user's agreement, reconcile the spec's `Artifact Plan` to `inline` or `required`. An inline release entry must link its guidance; no separate release file is necessary when that guidance suffices.
