---
name: ai-sdlc-ux-handoff-author
description: Author or revise UX/Figma handoff artifacts in `docs/ai-sdlc/02-ux-designs/` for major UI-facing work.
---

# AI SDLC UX Handoff Author

## Locate the AI SDLC workspace

- Read `.ai-tooling.local.json` at the repository root. If it sets `workspace_root`, resolve that path against the repository root (`~` is the home directory); that folder is the AI SDLC workspace. Otherwise the workspace is the repository root.
- Every `.ai-dev/`, `docs/ai-sdlc/`, `DESIGN.md`, and `tools/validate_ai_sdlc_artifacts.py` path in this skill is relative to the workspace. Source code, tests, and Git operations always stay in the repository.
- Repository paths inside `.ai-dev/ai-sdlc.local.json` are relative to the workspace.
- If the workspace has neither `docs/ai-sdlc/` nor `.ai-dev/`, do not create them. Tell the user the AI SDLC workspace was not found and ask them to run `igniteforge init`, adding `--workspace DIR` when the project keeps these files outside the repository.

## When to use

Use only after the user confirms this skill should be applied. Use it for major UI-facing work such as new screens, redesigns, complex flows, interaction-heavy changes, responsive behavior changes, or design-system-impacting work.

This skill turns actual design decisions into implementation-ready UX handoff notes. It does not implement UI code.

## Figma Access and Evidence

- Use Figma MCP only when the connection is available, the user has authorized inspection, and the supplied link identifies the relevant file, page, frame, or component.
- If MCP is unavailable or access fails, continue from user-provided screenshots, exports, annotations, and written design context. Record which evidence was available and which frames could not be inspected.
- Treat direct links as references, not proof that their contents were inspected. Do not claim visual details, states, measurements, or approval that were not visible in the available evidence.
- Keep design inspection read-only. Do not edit Figma files or create frames unless the user explicitly requests and authorizes that separate action.

## Reconciliation scope pattern

Scope is between spec and technical design. This skill may update the linked spec when UX scope or the `02-ux-designs/` Artifact Plan row changes, and it should avoid broader downstream rewrites unless explicitly requested.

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

- Before writing the UX handoff, inspect `.ai-dev/ai-sdlc.json` when it exists; it is checked-in system metadata containing only logical participants.
- Read optional machine-local paths from `.ai-dev/ai-sdlc.local.json` when present, and create or update UX artifacts only in the current AI SDLC workspace unless the user explicitly asks otherwise.
- Use local paths only for optional product UI, frontend, or design-system inspection; missing local paths should produce explicit assumptions or questions, not block current-repo UX handoff work.
- When cross-repo context matters, include a compact `System Context` section naming affected participants, design-system ownership, and frontend coordination assumptions.

## DESIGN.md Consumption

- For UI-facing work, read workspace-root `DESIGN.md` when it exists before evaluating UX decisions. Treat its exact tokens as normative and its Markdown as the repository-wide design rationale.
- Let approved feature UX define feature-specific flows and behavior, but flag any proposed departure from `DESIGN.md` as an explicit design-system impact requiring ownership and approval.
- Do not create or edit `DESIGN.md` with this skill. Route approved repository-wide changes through `ai-sdlc-ui-design-system-initializer`.

## Artifact Plan routing

Choose the output destination before following the workflow below, using the spec's `02-ux-designs/` row:

- `required`: create or update the separate UX artifact at the stage path.
- `inline`: write or consume the stage's guidance at the linked section. Use only the relevant template content; later instructions to write a stage file do not apply. Finish without creating a separate UX artifact.
- `not-needed`: do not create feature-specific stage guidance or a separate file. If the user requested analysis or review, return it in chat; the plan does not cancel the requested analysis.
- `defer`: report the trigger and do not create a stage file until the trigger is reached and the plan is reconciled.

An explicit request to write a separate artifact can change this choice; reconcile the spec's `Artifact Plan` before creating that file. Preserve existing guidance and links. Writing stage-specific findings at an authorized inline destination does not authorize changes to surrounding requirements. Review and release stages still need explicit authorization to change upstream intent or artifact decisions; otherwise report proposed changes in chat and do not create a conflicting file.

## Workflow

1. Confirm the user wants the UX handoff author skill for this feature.
2. Read the relevant spec and its Artifact Plan, then follow Artifact Plan routing above. When `inline`, use the linked destination; do not create a separate stage file. For `not-needed` or an unresolved `defer`, perform any requested analysis in chat and finish without writing stage artifacts.
3. Read the prompt pack in `docs/ai-sdlc/02-ux-designs/` when one exists.
4. Read workspace-root `DESIGN.md` when it exists, then inspect relevant UI patterns, other design-system sources, and frontend code only enough to understand implementation constraints. If it is absent, record that the UX handoff had no repository-wide design source.
5. Determine the Figma evidence source. When authorized Figma MCP access is available, inspect the supplied final frames through MCP. Otherwise, use the supplied screenshots, exports, annotations, and written context and record the access limitation.
6. Use `docs/ai-sdlc/templates/ux-design-template.md` as the starting structure.
7. For `required`, create or update `docs/ai-sdlc/02-ux-designs/YYYY-MM-DD-<feature>.md`; for `inline`, update only the linked destination.
8. Capture Figma links, inspected evidence, frame names, design status, screen inventory, states, responsive behavior, accessibility notes, copy/content notes, design-system impact, open questions, and UX signoff.
9. Reconcile the linked spec when `02-ux-designs/` should be `required`, `inline`, `not-needed`, or `defer` differently than the current Artifact Plan.

## Output requirements

- When *creating* a document, set `author` to the git user name (run `git config user.name`); if a name is returned, append the agent display name and model in brackets, e.g., `Jane Smith [GitHub Copilot / gpt-4o]`. If no git user is configured, use only the bracketed agent identifier, e.g., `[Claude / claude-opus-4-5]`. When *updating* an existing document, leave `author` unchanged and instead append your identity to the `contributors` list if not already present.
- Populate the compact AI Metrics line near the top of the document when creating or updating it:
  - `revision`: increment by 1 each time the document is substantively updated (starts at 1 for the initial draft).
  - `artifacts_consulted`: count of distinct files, documents, and code paths read during this session to produce the output.
  - `clarification_turns`: number of back-and-forth exchanges with the user before the document was finalized in this session.
- Include exact Figma links or explicitly state that links are pending, and distinguish MCP-inspected frames from user-supplied or inaccessible references.
- Link workspace-root `DESIGN.md` when it exists, or mark it `N/A - not present`.
- Mark implementation-blocking UX questions with `[BLOCKER]`.
- State whether the design is draft, ready for review, approved, blocked, or superseded.
- Use authorized Figma MCP inspection when available; otherwise use supplied evidence and clearly record the limitation. Never claim design details that were not inspected or provided.
- Respect the spec's `Artifact Plan`; do not create a separate UX design doc when the spec says `inline` or `not-needed` unless that plan is reconciled in the same pass.

## Review focus

- implementation-ready screen and state coverage
- responsive behavior and accessibility expectations
- design-system reuse or impact
- alignment with `DESIGN.md`, including explicit treatment of proposed shared-pattern changes
- copy/content clarity
- unresolved UX decisions before task planning
