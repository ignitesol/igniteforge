---
name: ai-sdlc-design-author
description: Author or revise a technical design document in `docs/ai-sdlc/02-designs/` with tradeoffs, risks, and alternatives.
---

# AI SDLC Design Author

## Locate the AI SDLC workspace

- Read `.ai-tooling.local.json` at the repository root. If it sets `workspace_root`, resolve that path against the repository root (`~` is the home directory); that folder is the AI SDLC workspace. Otherwise the workspace is the repository root.
- Every `.ai-dev/`, `docs/ai-sdlc/`, `DESIGN.md`, and `tools/validate_ai_sdlc_artifacts.py` path in this skill is relative to the workspace. Source code, tests, and Git operations always stay in the repository.
- Repository paths inside `.ai-dev/ai-sdlc.local.json` are relative to the workspace.
- If the workspace has neither `docs/ai-sdlc/` nor `.ai-dev/`, do not create them. Tell the user the AI SDLC workspace was not found and ask them to run `igniteforge init`, adding `--workspace DIR` when the project keeps these files outside the repository.

## When to use

Use for non-trivial changes that affect architecture, APIs, data flow, background jobs, or operational behavior.

## Reconciliation scope pattern

Scope widens by lifecycle phase. As an authoring stage, this skill may update only its linked upstream artifact (`01-specs/`) and should avoid broad cross-phase rewrites.

## Document Size and Code Excerpt Policy

- Write for the engineers who will implement and review the change. Aim for a design they can review in about 20 minutes: roughly 3,000 words for a large feature, including sections the spec links to, and far less for a small one. This is a reading target, not a cap.
- Include something only if an implementer would otherwise get it wrong or have to decide it. Omit what the code or standard practice already settles, such as status-code mappings, page sizes, and log fields, unless other systems depend on it as a contract.
- Give each guarantee one home. Interfaces / Contracts defines exact public shapes, values, and compatibility commitments once. Technical Criteria give concise verification checks, referencing that contract or a spec `AC-n` instead of repeating its details. Proposed Approach explains the mechanism without repeating either list. Risks lists only what remains risky after mitigation; validation lists cases by `TC-n`; rollout lists ordered steps; UX guidance covers only behavior the spec does not already state.
- Use plain language: sentences of about 25 words or fewer, active voice, no slashes between alternatives, and no stacked parentheticals. When a draft runs long, remove content that fails the inclusion test; never shorten by compressing.
- Write only about the change. Do not describe the document, how it was produced, or what it does not authorize.
- Omit optional or conditional sections that do not add decision value; write `N/A - <reason>` only when an expected section would otherwise look accidentally missing.
- For small changes, use a short Summary, Proposed Approach, Technical Criteria, and the spec reference. Add contract detail only when needed, and omit unchanged data, irrelevant reference slots, and routine implementation notes. Use no minimum bullet count. Preserve every heading targeted by the spec's inline links, with the guidance that obligation needs.
- Make compatibility uncertainty actionable. Inspect relevant callers and tests before claiming a dependency or risk. Distinguish confirmed behavior from an unverified possibility. If a caller cannot be inspected, name the affected contract and a concrete check, its pass condition, and when it must run; add an owner only when known. Replace vague instructions such as "update callers if needed" with the result of that inspection or a bounded verification step. Raise consequential unresolved compatibility choices in Open Technical Decisions.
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

- Before designing, inspect `.ai-dev/ai-sdlc.json` when it exists; it is checked-in system metadata containing only logical participants.
- Read optional machine-local paths from `.ai-dev/ai-sdlc.local.json` when present, and create or update design artifacts only in the current AI SDLC workspace unless the user explicitly asks otherwise.
- Use local paths only for optional interface and dependency inspection; missing local paths should produce explicit assumptions or questions, not block current-repo design work.
- When cross-repo context matters, include a compact `System Context` section naming affected participants, contracts, dependency direction, and compatibility assumptions.

## DESIGN.md Consumption

- When the technical scope affects UI rendering, shared components, themes, or design tokens, read workspace-root `DESIGN.md` when it exists. Treat exact tokens as normative and Markdown as repository-wide rationale.
- Use linked UX artifacts for feature-specific behavior and `DESIGN.md` for shared visual constraints. Surface conflicts and proposed design-system changes in the technical design rather than resolving them silently.
- Do not create or edit `DESIGN.md` with this skill. Route approved repository-wide changes through `ai-sdlc-ui-design-system-initializer`.

## Artifact Plan routing

Choose the output destination before following the workflow below, using the spec's `02-designs/` row:

- `required`: create or update the separate design document at the stage path.
- `inline`: write or consume the stage's guidance at the linked section. Use only the relevant template content; later instructions to write a stage file do not apply. Finish without creating a separate design document.
- `not-needed`: do not create feature-specific stage guidance or a separate file. If the user requested analysis or review, return it in chat; the plan does not cancel the requested analysis.
- `defer`: report the trigger and do not create a stage file until the trigger is reached and the plan is reconciled.

An explicit request to write a separate artifact can change this choice; reconcile the spec's `Artifact Plan` before creating that file. Preserve existing guidance and links. Writing stage-specific findings at an authorized inline destination does not authorize changes to surrounding requirements. Review and release stages still need explicit authorization to change upstream intent or artifact decisions; otherwise report proposed changes in chat and do not create a conflicting file.

## Workflow

1. Read the relevant spec in `docs/ai-sdlc/01-specs/`, including its `Artifact Plan`, and read linked UX artifacts in `docs/ai-sdlc/02-ux-designs/` when present. For UI-affecting work, also read workspace-root `DESIGN.md` when it exists. Start from the spec's `Technical Impact`, confirming or correcting it, and locate the relevant code yourself; the spec carries no code citations. Create every section of this design that the spec's `inline` Artifact Plan links point to, with headings that match those links.
2. Follow Artifact Plan routing above. When `inline`, use the linked destination; do not create a separate stage file. For `not-needed` or an unresolved `defer`, perform any requested analysis in chat and finish without writing stage artifacts.
3. Inspect the current code path and identify integration points.
4. For `required`, create or update a design note in `docs/ai-sdlc/02-designs/YYYY-MM-DD-<feature>.md`; for `inline`, update only the linked destination.
5. Use `docs/ai-sdlc/templates/technical-design-template.md` as the starting structure.
6. Document the proposed approach, interfaces, technical criteria, UX handoff constraints when applicable, and failure modes. Choose the simplest mechanism that meets the criteria.
7. Record alternatives considered and why they were rejected. When the design introduces a new coordination, locking, or recovery protocol, include the simplest viable option, such as a single shared lock or guard, and explain why it is insufficient.
8. Put consequential choices and blockers that an engineering lead must settle in `Open Technical Decisions` near the top. Write each as a short decision record: context, options, recommendation, and consequences. Do not repeat them elsewhere in the document.
9. Reconcile linked artifacts: if the design changes scope, behavior, assumptions, or the spec's artifact-plan decision for `02-designs/`, update the related spec in `docs/ai-sdlc/01-specs/` in the same pass, or explicitly note why no update is required. When the design settles a business-visible choice the spec leaves open, such as which task or role may do what, record it in the spec's Proposed Behavior as a proposal with a decision for agreement, reconcile affected Acceptance Criteria, and report the change. Do not silently treat it as approved or implement it before agreement. Keep the spec business-facing: return business-visible changes, external commitments, and Technical Impact corrections; internal technical decisions stay in the design. Derive the design from the approved behavior and AC IDs; do not independently invent a different product.

## Output requirements

- When *creating* a document, set `author` to the git user name (run `git config user.name`); if a name is returned, append the agent display name and model in brackets, e.g., `Jane Smith [GitHub Copilot / gpt-4o]`. If no git user is configured, use only the bracketed agent identifier, e.g., `[Claude / claude-opus-4-5]`. When *updating* an existing document, leave `author` unchanged and instead append your identity to the `contributors` list if not already present.
- Populate the compact AI Metrics line near the top of the document when creating or updating it:
  - `revision`: increment by 1 each time the document is substantively updated (starts at 1 for the initial draft).
  - `artifacts_consulted`: count of distinct files, documents, and code paths read during this session to produce the output.
  - `clarification_turns`: number of back-and-forth exchanges with the user before the document was finalized in this session.
- Write testable technical guarantees (contracts, compatibility, limits, error handling) as `Technical Criteria` with stable `TC-n` IDs, naming the spec criterion (`AC-n`) each supports when one applies. Many guarantees support no single criterion; do not restate the spec's scenarios to create one. Preserve IDs across revisions; never renumber or reuse them.
- Before finishing, remove repeated contract details from Summary, Technical Criteria, and Implementation Notes. Keep enough context for each check to be verifiable through a named contract, section, or criterion reference; brevity must not hide an unresolved decision or required guidance.
- Respect the spec's `Artifact Plan`; do not create a separate design doc when the spec says `inline` or `not-needed` unless that plan is reconciled in the same pass.
- For UI-affecting work, link workspace-root `DESIGN.md` when it exists, or mark it `N/A - not present`, and document any shared design-system impact.

## Review focus

- correctness and simplicity
- coupling and blast radius
- migration/compatibility concerns
- operability and debugging impact
- alignment with `DESIGN.md` for UI-affecting technical decisions
- alignment between design decisions and the current spec; flag drift before reconciling

## Release plan consistency

If the work introduces a migration, data change, coordination, or rollback concern while `06-releases/` is `not-needed`, flag the mismatch and, with the user's agreement, reconcile the spec's `Artifact Plan` to `inline` or `required`. An inline release entry must link its guidance; no separate release file is necessary when that guidance suffices.
