---
name: ai-sdlc-ui-design-system-initializer
description: Create or refresh a workspace-root `DESIGN.md` by inspecting an existing UI, design tokens, component library, and approved design guidance. Use when a UI-owning repository needs a persistent visual source of truth, when agents are producing inconsistent interfaces, or when UX and Figma workflows need shared design-system constraints.
---

# AI SDLC UI Design System Initializer

Create an evidence-based, repository-wide `DESIGN.md` that humans and coding agents can use to keep UI work visually and behaviorally consistent.

## Locate the AI SDLC workspace

- Read `.ai-tooling.local.json` at the repository root. If it sets `workspace_root`, resolve that path against the repository root (`~` is the home directory); that folder is the AI SDLC workspace. Otherwise the workspace is the repository root.
- Every `.ai-dev/`, `docs/ai-sdlc/`, `DESIGN.md`, and `tools/validate_ai_sdlc_artifacts.py` path in this skill is relative to the workspace. Source code, tests, and Git operations always stay in the repository.
- Repository paths inside `.ai-dev/ai-sdlc.local.json` are relative to the workspace.
- If the workspace has neither `docs/ai-sdlc/` nor `.ai-dev/`, do not create them. Tell the user the AI SDLC workspace was not found and ask them to run `igniteforge init`, adding `--workspace DIR` when the project keeps these files outside the repository.

## Confirmation and Applicability

- Confirm that the user wants this skill applied before inspecting files or writing `DESIGN.md`.
- Establish that the current repository owns a product UI, design system, or shared component library.
- If the repository is backend-only, infrastructure-only, or otherwise does not own UI decisions, explain why `DESIGN.md` is not applicable and do not create it.
- Treat `DESIGN.md` as repository-wide design-system guidance, not a replacement for feature-specific UX artifacts in `docs/ai-sdlc/02-ux-designs/`.

## Document Size and Code Excerpt Policy

- Default to brief, decision-oriented documents: 3-6 bullets per section is usually enough; expand only when UI complexity, accessibility, product variants, or handoff needs justify it.
- Omit sections that do not add decision value instead of filling them with generic design advice.
- Reference implementation details by file path, token name, or component name instead of copying source code.
- Do not include complete source files, large code blocks, generated diffs, or long logs in `DESIGN.md`.
- Use fenced code blocks only for short essential excerpts; keep code excerpts to 12 lines or fewer and prefer structured tokens or inline identifiers.

## Repository Inspection Boundaries

- Start with tracked, project-owned UI source, styles, design tokens, component stories, tests, configuration, and relevant documentation. Prefer `git ls-files` or equally scoped file lists when available.
- Use focused path and pattern searches; do not perform unrestricted whole-repository reads for discovery.
- Exclude archived, dependency, vendored, generated, compiled, build, cache, and coverage content by default, including `archive/`, `node_modules/`, `vendor/`, `.venv/`, `dist/`, `build/`, `.next/`, `coverage/`, cache directories, bundles, and source maps.
- Treat lockfiles and generated metadata as targeted evidence only; do not load them wholesale unless directly required.
- Inspect excluded paths only for a concrete task need or finding, and record why the inspection scope expanded.

## AI SDLC System Context

- Inspect `.ai-dev/ai-sdlc.json` when it exists; it is checked-in system metadata containing only logical participants.
- Read optional machine-local paths from `.ai-dev/ai-sdlc.local.json` when present to identify which participant owns the product UI or shared design system.
- Use local paths only for optional cross-repo evidence. Missing local paths should produce explicit assumptions or focused questions, not block work in the current repository.
- Create or update `DESIGN.md` only in the current UI-owning repository's AI SDLC workspace unless the user explicitly authorizes another target; do not duplicate a child repository's design-system ownership.

## Required References

- Read [references/design-md-format.md](references/design-md-format.md) before creating or structurally rewriting `DESIGN.md`.
- Use [assets/DESIGN.template.md](assets/DESIGN.template.md) as the starting structure for a new file, removing placeholders and irrelevant sections.
- When internet access is available and format precision matters, verify the current alpha specification at `https://github.com/google-labs-code/design.md/blob/main/docs/spec.md` before adopting newly introduced fields.

## Evidence and Decision Rules

Use evidence in this order:

1. Existing approved design-system documentation and tokens.
2. Shared component-library code, themes, and component stories.
3. Approved Figma links or explicit user-provided brand guidance.
4. Repeated patterns in representative production UI.
5. User-confirmed proposals where the repository is inconsistent or incomplete.

- Do not turn a one-off implementation detail into a repository-wide rule without corroborating evidence.
- Do not invent brand intent, token values, component behavior, or accessibility guarantees.
- Ask focused questions when authoritative sources conflict or when a choice would materially change the design language.
- Keep proposed but unapproved choices out of normative tokens. Record unresolved decisions as clearly owned follow-ups when the user cannot resolve them now.

### No-Evidence Setup

- If the repository has no existing UI, tokens, component library, approved design guidance, or other usable evidence, but the user still wants `DESIGN.md`, create it from decisions the user explicitly confirms.
- Explain that the document will establish the initial shared design direction rather than describe an existing implementation.
- Ask only the questions needed to make stable repository-wide rules. Cover product and audience, brand assets or desired visual direction, color and typography choices, layout and responsive priorities, shared component states, and accessibility requirements when those choices are not already supplied.
- Do not fill gaps with assumed token values or guarantees. Leave a clearly owned follow-up for any decision the user cannot make, and omit the related normative token or rule until it is confirmed.

## Workflow

1. Confirm skill use, UI applicability, target repository, and whether the task is to create or refresh `DESIGN.md`.
2. Inspect any existing `DESIGN.md` before other sources. Preserve deliberate rules and identify stale, unsupported, or conflicting statements.
3. Inspect representative tokens, global styles, theme configuration, shared components, UI states, responsive rules, accessibility conventions, and design-system documentation within the repository boundaries.
4. Summarize the detected visual language and conflicts. Interview the user only for decisions that cannot be safely derived from authoritative evidence. When no usable evidence exists but the user wants `DESIGN.md`, explain that this is an initial design-system setup and ask focused questions to establish the required shared rules.
5. Create or update workspace-root `DESIGN.md`. Keep exact values in YAML frontmatter and put intent, usage rules, and exceptions in Markdown.
6. Cover the UI system sufficiently for implementation: visual direction, colors, typography, spacing and layout, elevation, shapes, component variants and interaction states, responsive behavior, accessibility, imagery or icons when relevant, and practical do's and don'ts.
7. Re-read the result against the implementation evidence. Check token references, units, section ordering, internal consistency, and whether every normative statement is supported or user-confirmed.
8. Report the evidence consulted, important assumptions, conflicts resolved, unresolved decisions, and whether related UX/Figma skills can now treat `DESIGN.md` as their primary visual reference.

## Update Safety

- Preserve user-authored guidance unless evidence clearly shows it is stale or the user approves a new direction.
- Prefer targeted edits over rewriting an established `DESIGN.md`.
- Explain material token changes because they may affect many screens and components.
- Do not modify UI implementation merely to make it match the generated document unless the user separately asks for implementation changes.
- When implementation and approved guidance disagree, document the approved rule and report the implementation drift instead of silently legitimizing the mismatch.

## Output Requirements

- Place the file at `<workspace>/DESIGN.md` (the repository root unless the AI SDLC workspace lives elsewhere).
- Use optional YAML frontmatter only for exact machine-readable tokens such as colors, typography, spacing, rounded shapes, and stable component properties.
- Keep Markdown human-readable and explain where and why rules apply.
- Include component states such as hover, focus, active, disabled, loading, empty, error, and success when they are part of the shared UI language.
- Include responsive and accessibility rules that are supported by project policy or implementation evidence.
- Use plain-language comments or explanations for any non-obvious examples added to the document.
- Do not claim Figma approval, accessibility compliance, or browser behavior that was not verified.

## Completion Criteria

- `DESIGN.md` exists in the UI-owning repository's AI SDLC workspace and follows the local format reference.
- Exact tokens do not conflict with the prose, and token references resolve to existing values.
- Repository-wide UI rules are evidence-based or explicitly user-confirmed.
- Material inconsistencies and unresolved decisions are reported rather than hidden.
- The result gives UX, Figma, implementation, and review workflows enough shared context to avoid inventing a new visual language per feature.
