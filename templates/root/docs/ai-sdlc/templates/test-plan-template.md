---
feature: <feature-name>
stage: test-plan
date: YYYY-MM-DD
author: <name>
contributors: []
reviewers: []
related_pr: <url-or-na>
related_issue: <url-or-id>
related_spec: docs/ai-sdlc/01-specs/YYYY-MM-DD-<feature>.md
related_ux_design: <path-or-na>
related_design: <path-or-na>
related_tasks: <path-or-na>
---

# Test Plan: <feature>
<sub>AI Metrics: rev <code>1</code> | artifacts <code>n</code> | clarifications <code>n</code></sub>

<!-- guidance: Keep this compact AI Metrics line updated when the document changes. -->
<!-- guidance: Make this risk-driven. Do not write exhaustive tests for low-risk work if cost is high. -->

## References

- Spec: `docs/ai-sdlc/01-specs/YYYY-MM-DD-<feature>.md`
- UX Design:
  <!-- guidance: Link `docs/ai-sdlc/02-ux-designs/...` for major UI-facing work or mark N/A. -->
- Design:
  <!-- guidance: Link `docs/ai-sdlc/02-designs/...` or mark N/A for small changes. -->
- Task Breakdown:
  <!-- guidance: Link `docs/ai-sdlc/03-tasks/...` if implementation plan exists. -->

## Risk Summary

- 
<!-- guidance: List top regression risks and user-impact severity. 2-6 bullets is typical. -->
<!-- example: Medium risk: template mapping changes may mark many files outdated in consumer repos. -->

## Coverage Plan

- Unit:
- Integration:
- End-to-end:
- Manual:
<!-- guidance: For major UI work, include visual/UX handoff checks for key Figma-defined states and responsive behavior. -->
<!-- guidance: State what will be tested, where, and why. -->
<!-- guidance: If a category is not applicable, say "N/A" with a reason. -->
<!-- example: End-to-end: N/A in v1 because no workflow or deployment behavior changes. -->

## Test Cases

- [ ] Happy path
- [ ] Failure path
- [ ] Regression path
<!-- guidance: Replace placeholders with concrete scenarios and expected outcomes. Cite the spec `AC-n` and design `TC-n` IDs each case verifies. -->
<!-- example: [ ] IgniteForge health check reports root scaffold files as present after init on a clean repo -->
<!-- conditional: Add "migration rollback", "idempotency", "retry behavior", or "permissions" cases when relevant. -->

## Observability / Debugging Notes

- 
<!-- guidance: Include logs, metrics, traces, feature flags, or commands that help diagnose failures. -->
<!-- example: Use --style minimal --no-color for grep-friendly CLI output in CI logs. -->

## Out of Scope / Deferred Tests

- 
<!-- guidance: List important tests intentionally deferred and why (time, environment, tooling limits). -->
<!-- guidance: This prevents silent coverage gaps. -->
