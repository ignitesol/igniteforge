---
feature: <feature-name>
stage: review
review_type: <implementation|security|performance|migration|release-readiness>
date: YYYY-MM-DD
author: <name>
contributors: []
reviewers: []
related_pr: <url-or-na>
related_issue: <url-or-id>
related_spec: docs/ai-sdlc/01-specs/YYYY-MM-DD-<feature>.md
---

# Review Note: <feature> (<review type>)
<sub>AI Metrics: rev <code>1</code> | artifacts <code>n</code> | clarifications <code>n</code></sub>

<!-- guidance: Keep this compact AI Metrics line updated when the document changes. -->
<!-- guidance: <review type> examples: implementation review, security review, performance review, migration review. -->

## References

- Spec: `docs/ai-sdlc/01-specs/YYYY-MM-DD-<feature>.md`
- UX Design:
  <!-- guidance: Link `docs/ai-sdlc/02-ux-designs/...` for major UI-facing work or mark N/A. -->
- Design System: `DESIGN.md | N/A - not present | N/A - no UI changes`
  <!-- guidance: Link workspace-root DESIGN.md when the reviewed changes affect UI, themes, shared components, or tokens. -->
- Design:
  <!-- guidance: Link `docs/ai-sdlc/02-designs/...` or mark N/A. -->
- Task Breakdown:
  <!-- guidance: Link `docs/ai-sdlc/03-tasks/...` when applicable. -->
- Test Plan:
  <!-- guidance: Link `docs/ai-sdlc/04-test-plans/...` when applicable. -->
- PR / Commit Range:
  <!-- guidance: Link the PR and/or commit range being reviewed. -->

## Scope Reviewed

- 
<!-- guidance: List files, components, or behaviors reviewed so readers know what is NOT covered. -->

## Acceptance Criteria Check

- Criterion:
  - Result: pass | fail | partial | not-applicable
  - Evidence:
<!-- guidance: Copy the spec's business rules (`AC-n`) and the design's technical criteria (`TC-n`), and evaluate each one explicitly. -->
<!-- guidance: Add one bullet block per criterion. -->

## Severity Summary

- Blocking:
  <!-- guidance: Must-fix before merge/release. Use [] if none. -->
- Should-fix:
  <!-- guidance: Important issues that should be fixed before merge when practical. -->
- Nit / Follow-up:
  <!-- guidance: Low-risk improvements or style/maintainability notes. -->

## Findings

- 
<!-- guidance: Findings first. Order by severity/impact. -->
<!-- guidance: Include evidence (file paths, behaviors, commands) and a suggested fix or next step. -->
<!-- example: Medium: default_prompt values reference non-existent docs/ai-sdlc/specs path after folder renaming; update agent YAML prompts to numbered folders. -->
<!-- conditional: If no findings, explicitly write "No findings" and note residual risks/testing gaps. -->
<!-- guidance: Prefix findings with severity labels when possible, e.g. [Blocking], [Should-fix], [Nit]. -->

## Design Mismatches

- 
<!-- guidance: Note where implementation deviates from DESIGN.md, the UX design, technical design, or spec intent. -->
<!-- conditional: If no design doc exists, write "N/A (no design doc)". -->
<!-- conditional: If no mismatches, write "None observed". -->

## Test Coverage Gaps

- 
<!-- guidance: Call out missing/weak tests and why they matter (regression risk, edge case, rollout confidence). -->
<!-- guidance: Reference the test plan when available. -->
<!-- conditional: If coverage is adequate, say so explicitly and mention any residual manual checks. -->

## Decisions / Follow-ups

- 
<!-- guidance: Record accepted tradeoffs, deferred work, owners, and dates when possible. -->

## Residual Risks

- 
<!-- guidance: What could still go wrong after current fixes? Mention monitoring or review triggers. -->
