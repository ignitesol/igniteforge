# Developer and AI Agent Skill Usage Guide

This guide explains which IgniteForge skills developers and AI agents should use, when they should use them, and whether each skill is compulsory or optional. It is based on the skill definitions under `templates/common/skills/` and the AI SDLC workflow under `templates/root/docs/ai-sdlc/`.

## Core Rule

Use skills when they add durable context, reduce implementation risk, or provide specialized guidance. Do not create process artifacts just for ceremony. For simple typo, comment, or tiny documentation changes, no skill is normally required.

Before using a skill that requires explicit confirmation, ask the user first. Tool access, including an available Figma MCP connection, does not replace user approval.

For feature work that uses AI SDLC artifacts, the first spec must define an `Artifact Plan` for every downstream phase:

See the [Artifact Plan definitions and inline-link rules](../README.md#per-feature-artifact-plan).

When `.ai-tooling.local.json` sets `workspace_root`, the `.ai-dev/`, `docs/ai-sdlc/`, `DESIGN.md`, and validator paths in this guide are relative to that workspace folder rather than the repository. Skills may also be installed globally (`igniteforge init --skills-location global`) instead of in the repository's assistant folders.

## Numbered Lifecycle

| Step | Skill | Compulsory? | Use When | Primary Output |
| --- | --- | --- | --- | --- |
| 0 | `ai-sdlc-system-files-initializer` | Compulsory after bootstrap when `.ai-dev/` files are new or still contain TODO placeholders | A repo has just been initialized with IgniteForge, or architecture/legal/security constraints are still generic | `.ai-dev/ARCHITECTURE.md`, `.ai-dev/LEGAL.md`, `.ai-dev/SECURITY.md` |
| 0A | `ai-sdlc-ui-design-system-initializer` | Optional, but compulsory for UI-owning repos when agents need a stable shared design source | A repository owns product UI, a design system, or shared components and lacks reliable `DESIGN.md` guidance | Root `DESIGN.md` |
| 1 | `ai-sdlc-spec-author` | Compulsory for new features, behavior changes, ambiguous requests, and larger bug fixes | The team needs a short Summary and Current Behavior in business terms, business decisions, Proposed Behavior (workflows, business rules, and examples) and concise Acceptance Criteria, limitations and assumptions, high-level technical impact, and downstream artifact decisions | `docs/ai-sdlc/01-specs/YYYY-MM-DD-<feature>.md` |
| 1A | `ai-sdlc-figma-prompt-author` | Optional and non-blocking | A UI-facing feature has a spec and the team wants structured prompts for first-pass Figma screens or variants | `docs/ai-sdlc/02-ux-designs/YYYY-MM-DD-<feature>-figma-prompts.md` |
| 2 | `ai-sdlc-ux-handoff-author` | Optional by default; compulsory when the spec marks `02-ux-designs/` as `required` | Major UI-facing work, new screens, redesigns, complex flows, responsive behavior changes, or design-system impact | `docs/ai-sdlc/02-ux-designs/YYYY-MM-DD-<feature>.md` |
| 3 | `ai-sdlc-design-author` | Optional by default; compulsory when the spec marks `02-designs/` as `required` | Non-trivial changes affect architecture, APIs, data flow, background jobs, integrations, or operational behavior | `docs/ai-sdlc/02-designs/YYYY-MM-DD-<feature>.md` |
| 4 | `ai-sdlc-implementation-planner` | Optional by default; compulsory when the spec marks `03-tasks/` as `required` or implementation is large enough to need a ledger | A spec/design exists and work should be split into ordered, reviewable tasks with validation evidence | `docs/ai-sdlc/03-tasks/YYYY-MM-DD-<feature>.md` |
| 5 | `ai-sdlc-test-strategy` | Usually compulsory for feature work; separate document is compulsory when the spec marks `04-test-plans/` as `required` | High-risk work, unclear coverage decisions, integration/E2E risk, major UI behavior, or regression-sensitive changes | `docs/ai-sdlc/04-test-plans/YYYY-MM-DD-<feature>.md` or inline test plan |
| 6 | `ai-sdlc-implementer` | Use when executing from a task document, design, or spec | Implementation is ready from a task document, design, or spec | Code changes, tests, docs updates, and updated execution record |
| 7 | `ai-sdlc-pr-review` | Optional by default; compulsory when the spec marks `05-reviews/` as `required` or the change is high-risk | Reviewing implementation against specs, UX, technical design, tests, and documented acceptance criteria | `docs/ai-sdlc/05-reviews/YYYY-MM-DD-<feature>-pr-review.md` |
| 8 | `ai-sdlc-release-readiness` | Compulsory for production-impacting changes, migrations, billing/auth, background jobs, external integrations, or when the spec marks `06-releases/` as `required` | A change needs rollout, monitoring, failure thresholds, or rollback instructions before deployment | `docs/ai-sdlc/06-releases/YYYY-MM-DD-<feature>.md` |

## Typical Use Cases

### Large or High-Risk Feature

If the repository was just bootstrapped or its `.ai-dev/` files still contain TODO placeholders, first use `ai-sdlc-system-files-initializer`. Otherwise, use the existing system files and start with the feature spec.

1. Use `ai-sdlc-spec-author`.
2. Use `ai-sdlc-ux-handoff-author` for major UI work.
3. Use `ai-sdlc-design-author` for architecture, APIs, data flow, integrations, or operations.
4. Use `ai-sdlc-implementation-planner`.
5. Use `ai-sdlc-test-strategy` after the task plan exists so test coverage can map to executable tasks.
6. Use `ai-sdlc-implementer` and keep the task ledger or Execution Status updated as the execution record.
7. Use `ai-sdlc-pr-review`.
8. Use `ai-sdlc-release-readiness` before deployment.

### UI-Heavy Feature

Before starting, confirm the repository is initialized:

- Use `ai-sdlc-system-files-initializer` only after a new bootstrap or when `.ai-dev/` files still contain TODO placeholders.
- Confirm whether the UI-owning repository has a reliable workspace-root `DESIGN.md`. With user confirmation, use `ai-sdlc-ui-design-system-initializer` when it does not.
- For UX review, connect Figma through MCP when the connection is available and the user has authorized design inspection. Otherwise, ask for direct frame links plus screenshots, exports, or written design context. The prompt-author skill remains an exploratory prompt-writing step and does not create or inspect Figma frames.

1. Use `ai-sdlc-spec-author` to define behavior and artifact requirements.
2. Optionally use `ai-sdlc-figma-prompt-author` when the team wants prompt packs for first-pass screens or variants.
3. Have a designer turn exploration into approved, implementation-ready Figma frames.
4. Use `ai-sdlc-ux-handoff-author` for screen inventory, Figma links or supplied design evidence, responsive states, accessibility, copy, and signoff.
5. Use `ai-sdlc-design-author` if UI changes also affect shared components, rendering architecture, state management, APIs, or design tokens.
6. Use `ai-sdlc-implementation-planner`.
7. Use `ai-sdlc-test-strategy` after the task plan exists.
8. Use `ai-sdlc-implementer` and keep the task ledger or Execution Status updated as the execution record.
9. Use `ai-sdlc-pr-review` when required by the `Artifact Plan` or warranted by risk.
10. Use `ai-sdlc-release-readiness` before deployment when the change is production-impacting or the `Artifact Plan` requires it.

### Security Review or Audit

1. Use `security-best-practices` for a single-repo security review, report, or secure coding guidance.
2. Use `ai-sdlc-system-security-audit` when the user requests participant-level, system-level, or cross-repo scope.
3. Fix one finding or tightly related finding group at a time after the report is reviewed.

## Implementation entry and progress

Use the [implementation entry and progress rules](../README.md#implementation-entry-and-progress) for task, design, and spec entries, validator commands, and the execution record location.

## Research Sources

This guide was derived from:

- `README.md`
- `templates/root/docs/ai-sdlc/README.md`
- `templates/common/skills/*/SKILL.md`
- `templates/root/docs/ai-sdlc/templates/*.md`
