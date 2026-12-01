---
feature: <feature-name>
stage: release
date: YYYY-MM-DD
author: <name>
contributors: []
reviewers: []
related_pr: <url-or-na>
related_issue: <url-or-id>
related_spec: docs/ai-sdlc/01-specs/YYYY-MM-DD-<feature>.md
release_window: <date-time-or-na>
---

# Release Checklist: <feature>
<sub>AI Metrics: rev <code>1</code> | artifacts <code>n</code> | clarifications <code>n</code></sub>

<!-- guidance: Keep this compact AI Metrics line updated when the document changes. -->
<!-- guidance: Use for deployable changes. For non-deployable repo/process changes, keep this short and adapt sections as needed. -->

## References

- Spec: `docs/ai-sdlc/01-specs/YYYY-MM-DD-<feature>.md`
- UX Design:
  <!-- guidance: Link `docs/ai-sdlc/02-ux-designs/...` for major UI-facing work or mark N/A. -->
- Design:
  <!-- guidance: Link `docs/ai-sdlc/02-designs/...` or mark N/A. -->
- Test Plan:
  <!-- guidance: Link `docs/ai-sdlc/04-test-plans/...` covering release-critical scenarios. -->
- Review Notes:
  <!-- guidance: Link `docs/ai-sdlc/05-reviews/...` entries that informed rollout decisions. -->

## Preconditions

- [ ] 
<!-- guidance: Include approvals, tests passing, migration readiness, docs updated, and feature-flag setup as applicable. -->
<!-- conditional: Add security/perf sign-off items for high-risk changes. -->

## Rollout Steps

1. 
2. 
<!-- guidance: Write exact operator steps in order. Include canary/staged rollout if used. -->
<!-- conditional: If rollout is fully automated, document the trigger and verification checkpoints instead of manual commands. -->

## Monitoring Signals

- 
<!-- guidance: List metrics, logs, alerts, dashboards, and thresholds to watch after rollout. -->
<!-- example: Error rate >2x baseline for 10 minutes triggers rollback review. -->

## Rollback Plan

- Trigger:
- Steps:
<!-- guidance: Be explicit about rollback triggers and whether rollback is safe/partial/irreversible. -->
<!-- conditional: Add "Data recovery" notes if schema or data migrations are involved. -->
