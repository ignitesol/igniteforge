---
feature: <feature-name>
stage: design
date: YYYY-MM-DD
author: <name>
contributors: []
reviewers: []
related_pr: <url-or-na>
related_issue: <url-or-id>
related_spec: docs/ai-sdlc/01-specs/YYYY-MM-DD-<feature>.md
related_ux_design: <path-or-na>
---

# Technical Design: <feature>
<sub>AI Metrics: rev <code>1</code> | artifacts <code>n</code> | clarifications <code>n</code></sub>

<!-- guidance: Keep this compact AI Metrics line updated when the document changes. -->
<!-- guidance: Use this for non-trivial changes. For a small change, keep the spec reference, a short Summary, Proposed Approach, and Technical Criteria; add only sections that carry a decision, contract, or required inline guidance. Omit unused headings and reference slots rather than filling them with N/A. Preserve headings targeted by the spec's inline links. Follow the design-author skill: about a 20-minute review for a large feature, each guarantee stated once, plain language. -->

## References

- Spec: `docs/ai-sdlc/01-specs/YYYY-MM-DD-<feature>.md`
  <!-- guidance: Required for non-trivial work. -->
- UX Design:
  <!-- guidance: Link `docs/ai-sdlc/02-ux-designs/...` for major UI-facing work or mark N/A. -->
- Design System: `DESIGN.md | N/A - not present | N/A - no UI impact`
  <!-- guidance: Link workspace-root DESIGN.md when technical decisions affect UI, themes, shared components, or tokens. -->
- Related Tasks:
  <!-- guidance: Optional initially; fill after task breakdown exists. -->
- Related Test Plan:
  <!-- guidance: Optional initially; fill after test plan exists. -->

## Summary

- 
<!-- guidance: Briefly state the technical change and its key decision. No minimum bullet count; do not repeat the spec or enumerate contract details. -->
<!-- example: Introduce templates/root/ namespace so repo-root docs can be managed without changing existing tool-specific template behavior. -->

## Open Technical Decisions

### TD-1: <Decision or blocker in a few words>

- Context: <Why this needs a decision.>
- Options: <Realistic options, including the simplest viable one.>
- Recommendation: <Option and why.>
- Consequences: <What follows, including what stays unresolved.>

<!-- conditional: Only consequential choices or blockers an engineering lead must settle. Omit when none remain. -->

## Proposed Approach

- 
<!-- guidance: Explain how the Technical Criteria are met in enough detail for another engineer to implement it; do not restate the criteria. Prefer the simplest mechanism that meets them. -->
<!-- guidance: Include component boundaries, control flow, and error handling behavior when applicable. -->
<!-- conditional: Add a sequence diagram or request/response flow if the feature crosses services. -->

## Interfaces / Contracts

- 
<!-- guidance: Define changed APIs, CLI flags, file formats, events, queues, or prompts that other systems depend on. Give exact shapes and values one home here, or reference the spec when it already defines the agreed contract. Leave unrelated status-code mappings, page sizes, and similar details to the code. -->
<!-- example: templates/root/<path> maps to <repo>/<path> during init and sync checks. -->
<!-- conditional: Omit when no contract detail is needed, unless the spec links here for required guidance. -->

## Technical Criteria

| ID | Guarantee | Supports |
|---|---|---|
| **TC-1** | <Testable contract, compatibility, limit, or error-handling guarantee> | <AC-n or na> |

<!-- guidance: These are concise technical verification checks. Reference the named contract or spec AC for exact details rather than copying shapes, values, or business scenarios. `Supports` is optional: use `na` when no single AC applies. Keep IDs stable across revisions and retain enough context to verify each check. -->

## Data / State Changes

- 
<!-- guidance: Describe persistent data, config, caches, background jobs, or managed files that change. -->
<!-- conditional: Omit when none change, unless linked inline guidance requires this heading. -->
<!-- conditional: Add subsections for "Migrations" and "Backfill" if database/data migrations are involved. -->
<!-- conditional: Add "Idempotency" notes for jobs or webhook processing. -->

## Risks and Mitigations

- 
<!-- guidance: List material residual risks with a fallback, prioritizing impact. Separate inspection findings from unverified possibilities. For an uninspected caller, name the affected contract and a concrete check with a pass condition and when it runs; name an owner only when known. Do not leave "update callers if needed" as the mitigation. Omit when no material residual risk remains, unless required by an inline link. -->
<!-- example: Risk: root-level template support could target unintended files. Mitigation: limit v1 usage to docs/ai-sdlc and review template additions. -->

## Alternatives Considered

- 
<!-- guidance: Include 1-3 realistic alternatives and why they were rejected. For a new coordination, locking, or recovery protocol, include the simplest viable option. -->
<!-- guidance: This section is important for future maintainers revisiting tradeoffs. -->

## Implementation Notes

- 
<!-- guidance: Add practical notes for coding and review (file touch list, ordering constraints, test hooks, feature flags). -->
<!-- conditional: Omit when Proposed Approach already supplies the needed implementation guidance; do not repeat contracts or routine reminders. -->
<!-- conditional: Add "Rollout Plan Reference" link to the release checklist when production impact exists. -->

## Execution Status

<!-- conditional: Maintained by ai-sdlc-implementer when no task document is used; records progress, not design intent. Remove when not applicable. -->
- Baseline: `<branch@commit>`
- Done:
- Next action:
- Blockers:
- Validation: <commands/results or links>
