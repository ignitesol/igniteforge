---
name: ai-sdlc-figma-prompt-author
description: Draft optional prompt packs from specs for creating first-pass Figma screens before UX handoff.
---

# AI SDLC Figma Prompt Author

## Locate the AI SDLC workspace

- Read `.ai-tooling.local.json` at the repository root. If it sets `workspace_root`, resolve that path against the repository root (`~` is the home directory); that folder is the AI SDLC workspace. Otherwise the workspace is the repository root.
- Every `.ai-dev/`, `docs/ai-sdlc/`, `DESIGN.md`, and `tools/validate_ai_sdlc_artifacts.py` path in this skill is relative to the workspace. Source code, tests, and Git operations always stay in the repository.
- Repository paths inside `.ai-dev/ai-sdlc.local.json` are relative to the workspace.
- If the workspace has neither `docs/ai-sdlc/` nor `.ai-dev/`, do not create them. Tell the user the AI SDLC workspace was not found and ask them to run `igniteforge init`, adding `--workspace DIR` when the project keeps these files outside the repository.

## When to use

Use only after the user confirms this skill should be applied. Use it when a UI-facing feature has a spec and the team wants structured prompts for creating initial Figma screens or variants.

This skill produces design-starting prompts, not approved UX. Do not treat a prompt pack as implementation readiness.

## Reconciliation scope pattern

Scope is pre-UX and exploratory. This skill may update the linked spec only when it clarifies the `02-ux-designs/` Artifact Plan row; otherwise it should leave upstream intent unchanged and record assumptions in the prompt pack.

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

- Before authoring prompts, inspect `.ai-dev/ai-sdlc.json` when it exists; it is checked-in system metadata containing only logical participants.
- Read optional machine-local paths from `.ai-dev/ai-sdlc.local.json` when present, and create or update prompt-pack artifacts only in the current AI SDLC workspace unless the user explicitly asks otherwise.
- Use local paths only for optional product UI or design-system inspection; missing local paths should produce explicit assumptions or questions, not block current-repo prompt work.
- When cross-repo context matters, include a compact `System Context` section naming relevant participants, available UI/design-system context, and coordination assumptions.

## DESIGN.md Consumption

- For UI-facing work, read workspace-root `DESIGN.md` when it exists before drafting prompts. Treat its exact tokens as normative and its Markdown as the rationale for applying them.
- Use `DESIGN.md` as the primary repository-wide visual reference, then use the feature spec and approved UX sources for feature-specific behavior. Record conflicts instead of choosing a new visual direction silently.
- Do not create or edit `DESIGN.md` with this skill. Propose shared design-system changes in the prompt pack and route approved repository-wide updates through `ai-sdlc-ui-design-system-initializer`.

## Workflow

1. Confirm the user wants the Figma prompt-author skill for this feature.
2. Read the relevant spec in `docs/ai-sdlc/01-specs/`, including its `Artifact Plan`.
3. If `.ai-dev/ARCHITECTURE.md`, `.ai-dev/LEGAL.md`, or `.ai-dev/SECURITY.md` exist, read only relevant constraints that affect UX or copy.
4. For UI-facing work, read workspace-root `DESIGN.md` when it exists, then inspect existing UI patterns, copy, and other design-system sources as needed. If it is absent, continue with available evidence and record that no repository-wide design source was found.
5. Use `docs/ai-sdlc/templates/figma-prompt-pack-template.md` as the starting structure.
6. Create or update `docs/ai-sdlc/02-ux-designs/YYYY-MM-DD-<feature>-figma-prompts.md`.
7. Cover screen prompts, state prompts, responsive prompts, accessibility/copy prompts, design-system constraints, and a critique/refinement prompt.
8. Reconcile the linked spec only if the prompt work reveals that `02-ux-designs/` should be `required`, `inline`, `not-needed`, or `defer` differently than the current Artifact Plan.

## Output requirements

- When *creating* a document, set `author` to the git user name (run `git config user.name`); if a name is returned, append the agent display name and model in brackets, e.g., `Jane Smith [GitHub Copilot / gpt-4o]`. If no git user is configured, use only the bracketed agent identifier, e.g., `[Claude / claude-opus-4-5]`. When *updating* an existing document, leave `author` unchanged and instead append your identity to the `contributors` list if not already present.
- Populate the compact AI Metrics line near the top of the document when creating or updating it:
  - `revision`: increment by 1 each time the document is substantively updated (starts at 1 for the initial draft).
  - `artifacts_consulted`: count of distinct files, documents, and code paths read during this session to produce the output.
  - `clarification_turns`: number of back-and-forth exchanges with the user before the document was finalized in this session.
- State clearly that the prompt pack is optional and non-blocking.
- Do not call Figma APIs or claim generated Figma frames exist.
- Keep prompts concrete enough for a designer or Figma AI workflow to use as a starting point.
- Link workspace-root `DESIGN.md` in the prompt pack when it exists, or mark it `N/A - not present`.
- Make the design-system constraint prompt carry forward applicable `DESIGN.md` rules and identify proposed shared-pattern changes explicitly.
- Link the prompt pack from the UX design artifact later when one exists.

## Prompt focus

- user goal and product context
- screen inventory and layout intent
- interaction states and variants
- responsive behavior
- accessibility and copy
- design-system constraints
- critique and refinement before UX review
