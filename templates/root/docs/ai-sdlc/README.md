# AI SDLC Workspace

This workspace helps you (and AI) build features systematically—without drowning in process. It captures specs, designs, tasks, tests, and release plans in a structured way that keeps everyone (human and AI) on the same page.

## Why This Exists

Traditional approaches (PRs, issues, chat history) work for simple changes but break down for complex features:

- **AI agents lose context** when relying only on conversation history
- **Design decisions disappear** into closed PRs and forgotten Slack threads
- **New contributors struggle** to understand why things were built a certain way
- **Rework happens** when scope and acceptance criteria aren't explicit upfront

This workspace solves that by creating **persistent, discoverable artifacts** that capture the full lifecycle of a feature.

## Goals

- Keep human-readable artifacts for requirements, design, implementation planning, testing, reviews, and releases
- Give AI agents stable context to work from instead of relying only on chat history
- Make decisions and tradeoffs explicit so future contributors can audit changes
- Reduce rework by getting alignment on scope and approach before writing code

## How It Works

The typical flow for feature work:

1. Start with a feature spec in `01-specs/` — define the problem and acceptance criteria
2. Optionally create a Figma prompt pack in `02-ux-designs/` when the team wants structured prompts for first-pass screens or variants
3. For major UI-facing work, create a UX/Figma handoff in `02-ux-designs/`
4. Write a technical design in `02-designs/` for non-trivial engineering work
5. Break implementation into executable tasks in `03-tasks/`
6. Capture test strategy in `04-test-plans/` after task planning and before implementation
7. Execute against the linked artifacts using the `03-tasks/` document as a live ledger
8. Record focused reviews in `05-reviews/` (security, performance, reliability, etc.)
9. Prepare rollout and rollback notes in `06-releases/` for deployable changes

**This is guidance, not a gate.** Skip phases that don't add value (see table below).

**Workspace location.** This folder normally lives in the repository at `docs/ai-sdlc/`. A project can keep it, `.ai-dev/`, and `tools/` in a separate folder instead by running `igniteforge init --workspace DIR`; the folder is recorded as `workspace_root` in the repository's Git-excluded `.ai-tooling.local.json`, and skills resolve every AI SDLC path against it. Each developer runs that command once per checkout.

## Role Guides

- [Developer and AI agent skill guide](guides/developer-skill-guide.md): choose and sequence skills for common change types.
- [Designer handoff guide](guides/designer-guide.md): prepare inspectable Figma files and implementation-ready design evidence.

## Cross-Phase Reconciliation

Artifacts are linked across phases. If a later step changes approach, assumptions, or constraints, reconcile the linked artifacts so docs stay internally consistent.
Linked artifacts are files that share the same `<feature-slug>` across phase folders.

- Authoring phases (`01-specs/` to `04-test-plans/`) may update linked artifacts in the same pass when drift is confirmed.
- When no linked update is needed, explicitly note why each linked artifact is unchanged.
- Review and release phases (`05-reviews/`, `06-releases/`) are drift-detection first: record mismatches and create follow-up actions rather than broad direct rewrites.
- During release readiness, require explicit sign-off before modifying earlier-phase artifacts.
- Keep reconciliation scoped to linked artifacts for the same feature slug; avoid "update everything" edits.

## Phase Definitions

- `01-specs/` ([README](01-specs/README.md)): Define the problem, scope, user/API behavior, acceptance criteria, and key assumptions.
- `02-ux-designs/` ([README](02-ux-designs/README.md)): Capture Figma links, UX decisions, screen states, responsive behavior, accessibility notes, and implementation handoff details for major UI work.
- `02-designs/` ([README](02-designs/README.md)): Describe the technical approach, interfaces, tradeoffs, risks, and alternatives.
- `03-tasks/` ([README](03-tasks/README.md)): Break the work into ordered implementation steps, dependencies, validation checkpoints, and the live execution ledger used during implementation.
- `04-test-plans/` ([README](04-test-plans/README.md)): Capture risk-based test coverage, verification strategy, and regression targets.
- `05-reviews/` ([README](05-reviews/README.md)): Record focused reviews for important concerns such as security, performance, and reliability.
- `06-releases/` ([README](06-releases/README.md)): Prepare rollout, monitoring, and rollback guidance for deployable or production-impacting changes.

## When to Create Artifacts

Use judgment based on risk and complexity. This table shows typical patterns:

| Change type | 01 · Spec | 02 · UX design | 02 · Tech design | 03 · Tasks | 04 · Test plan | 05 · Review | 06 · Release |
|---|---|---|---|---|---|---|---|
| Typo / docs / comment | — | — | — | — | — | — | — |
| Small bug fix | Yes (brief) | If major UI | Skip* | Inline | Yes | Optional | If prod |
| Refactor | If scope unclear | If UI behavior changes | If complex | If complex | Yes | Yes | If prod |
| New feature (small) | Yes | If UI-facing | If ambiguous | If needed | Yes | Optional | If prod |
| New feature (large / high-risk) | Yes | If UI-facing | Yes | Yes | Yes | Yes | Yes |

**Legend:**
- `—` = usually not needed
- `Skip*` = skip but note the reason in another artifact (e.g., "N/A - straightforward fix" in spec)
- `Inline` = keep plan in spec/PR/issue instead of separate file
- `If prod` = required for production-impacting changes

**Example:** For a new payment gateway integration (large feature):
- `01-specs/2026-02-24-payment-gateway.md` — requirements, acceptance criteria
- `02-ux-designs/2026-02-24-payment-gateway.md` — required only if the gateway work includes major UI/UX changes
- `02-designs/2026-02-24-payment-gateway.md` — API choices, security model, error handling
- `03-tasks/2026-02-24-payment-gateway.md` — ordered implementation steps
- `04-test-plans/2026-02-24-payment-gateway.md` — unit, integration, security, and rollback tests
- `05-reviews/2026-02-24-payment-gateway-security.md` — security-focused review
- `06-releases/2026-02-24-payment-gateway.md` — rollout plan, monitoring, rollback procedure

## Per-Feature Artifact Plan

Decide the downstream document set when the spec is written. Every spec should establish an explicit artifact plan for `02-ux-designs/` through `06-releases/`, even when some stages are skipped.

When document preferences are unspecified, the spec author recommends a minimal document set and asks you to accept or adjust it in one short chat exchange. You choose documents and review needs, not framework labels. A separate tasks document is optional; implementation can proceed from the design or spec as described below. Existing choices are preserved, and follow-up questions are limited to needs that change the plan. Explicitly provisional or noninteractive runs may use an unconfirmed recommendation, identified in their summary. The questionnaire stays in chat; the spec records the resulting plan.

- Use one of these decisions for each downstream stage: `required`, `inline`, `not-needed`, or `defer`.
- `required` means a separate stage document must be created before that stage is considered complete.
- `inline`: the stage obligation applies; link its guidance with `[text](relative/path.md#anchor)` or `[text](#anchor)`, relative to the spec. The file must stay in the AI SDLC workspace and the anchor must resolve to exactly one heading. Later skills read that section.
- `not-needed`: no additional feature-specific obligation; a reason is required.
- `defer`: name a trigger; resolve UX, design, tasks, and test-plan decisions before implementation. Review/release decisions can wait for their trigger.

Heading anchors use lowercase text, retaining letters, digits, underscores, spaces, and hyphens, then replacing spaces with hyphens. For example, `related_spec handling` becomes `related_spec-handling`. Inline links may have an optional quoted title.

Later stage skills should read that artifact plan before creating a document. If reality changes, reconcile the plan in the spec in the same pass instead of silently creating extra stage documents.

## Implementation entry and progress

Use exactly one validator entry: `--task-doc`, `--design-doc`, or `--spec-doc`. A required task ledger takes precedence; otherwise use the design when present, then the spec. A spec entry is not allowed when a separate design is required. A design entry warns if the plan marks `02-designs/` as `inline` or `not-needed`; confirm the entry and reconcile any plan drift.

A present Artifact Plan must contain one valid row for each stage; malformed, duplicate, or missing rows fail validation. Legacy specs without an Artifact Plan remain supported with a warning. Explicit `[BLOCKER]` decisions with `Blocks: implementation` or `Blocks: coding` fail the implementation gate, including in legacy specs. Other scope-specific blockers still require implementer review; unrelated open questions are not automatic blockers. Fenced examples and comments do not count as live decisions or plan rows.

Entry documents and their `related_spec` references must resolve inside the AI SDLC workspace, including through symlinks. Required stage documents retain their existing first-match lookup behavior.

Run the validator from the AI SDLC workspace root, choosing the flag that matches the entry:

```bash
# Task-ledger entry:
python3 tools/validate_ai_sdlc_artifacts.py --root . --task-doc docs/ai-sdlc/03-tasks/YYYY-MM-DD-feature.md --mode implement
# Design entry when no task ledger is required:
python3 tools/validate_ai_sdlc_artifacts.py --root . --design-doc docs/ai-sdlc/02-designs/YYYY-MM-DD-feature.md --mode implement
# Spec-only entry when no separate design or task ledger is required:
python3 tools/validate_ai_sdlc_artifacts.py --root . --spec-doc docs/ai-sdlc/01-specs/YYYY-MM-DD-feature.md --mode implement
```

The implementer maintains the task ledger or the design's Execution Status. For spec-only work spanning sessions, it appends Execution Status to the spec; single-session work records evidence in the PR or final summary. Execution Status-only edits do not bump the document revision.

Migration, data-change, coordination, or rollback concerns rule out `06-releases/` being `not-needed`. Keep the guidance inline with a valid link or require a separate release artifact; reconcile mismatches with the user's agreement.

## Skip Rules

- **Use the full flow** for production-impacting or high-risk work
- **Require `02-ux-designs/`** for major UI-facing work; skip or inline it for small visual fixes with a reason
- **For small/localized fixes**, keep `01-specs/` short and skip `02-designs/` when appropriate
- **If you skip a stage**, note the reason in the nearest artifact (e.g., "Design: N/A - straightforward implementation")
- **Keep the same slug** (`YYYY-MM-DD-<feature-slug>.md`) across stage folders so artifacts stay linked

## Naming Convention

Use `YYYY-MM-DD-<feature-slug>.md` for all artifacts.

Rules:

- Use the same `<feature-slug>` across all stage folders for the same feature/workstream.
  - Example:
    - `01-specs/2026-02-23-ai-sdlc-scaffold.md`
    - `02-ux-designs/2026-02-23-ai-sdlc-scaffold.md`
    - `02-designs/2026-02-23-ai-sdlc-scaffold.md`
    - `04-test-plans/2026-02-23-ai-sdlc-scaffold.md`
- Choose a stable slug that describes the feature/workstream, not the implementation step.
  - Prefer `subscription-upgrade-flow` over `fix-endpoint-and-webhook`.
- Keep dates as the artifact creation date (not necessarily the merge/deploy date).

### Revisions and Replacement Artifacts

- Small updates to the same artifact:
  - Edit in place and update front matter (reviewer info, related PR, revision metadata).
- Major revision of the same stage artifact (new direction / significant rewrite):
  - Create a new file with a new date and the same `<feature-slug>`.
  - Link the old/new artifacts using front matter (for example `supersedes`) and the `## References` section.
- Parallel alternatives or experiments:
  - Use a suffix on the slug, for example `<feature-slug>-option-a` and `<feature-slug>-option-b`, then resolve to one selected artifact later.

The goal is stable cross-stage linkage by slug, with revision history tracked by date, revision metadata, and explicit references.

## Templates

Reusable templates for each phase are located in `templates/`:
- `feature-spec-template.md` — feature spec (`01-specs/`)
- `ux-design-template.md` — UX/Figma handoff (`02-ux-designs/`)
- `figma-prompt-pack-template.md` — optional Figma prompt pack (`02-ux-designs/`)
- `technical-design-template.md` — technical design (`02-designs/`)
- `task-breakdown-template.md` — implementation task breakdown (`03-tasks/`)
- `test-plan-template.md` — test strategy (`04-test-plans/`)
- `review-note-template.md` — review document (`05-reviews/`)
- `release-checklist-template.md` — release readiness (`06-releases/`)

Copy the appropriate template and customize it for your feature. Each template includes guidance on what to include and when to skip sections.
