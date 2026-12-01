---
feature: <feature-name>
stage: spec
date: YYYY-MM-DD
author: <name>
contributors: []
reviewers: []
related_pr: <url-or-na>
related_issue: <url-or-id>
supersedes: <path-or-na>
---

# Feature Spec: <feature>
<sub>AI Metrics: rev <code>1</code> | artifacts <code>n</code> | clarifications <code>n</code></sub>

<!-- guidance: Follow the spec-author skill; remove unused sections, placeholders, and comments. -->

**Business review:** <What the reviewer must do, e.g. decide D-1 and confirm the proposed behavior and acceptance criteria.>

<!-- conditional: Only when a reviewer must act. Use business terms throughout; code citations and technical detail belong in the technical design. -->

## Summary

- Problem: <Business pain in 1–3 sentences.>
- Goal: <The outcome, not the solution.>
- Who is affected: <Users/teams and what they will notice.>
- Non-goals: <Explicit exclusions.>

<!-- guidance: Use business terms; small changes may combine these into 1–2 bullets. -->

## Current Behavior

- <How a user recognizes the situation today, including the problem.>

<!-- guidance: Normally 3–6 bullets, or 1–2 for small changes; only inspection-confirmed behavior that users see, not processing order or tool configuration. No code citations. Label illustrative example data. -->

## Proposed Behavior

### <Feature topic>

<Explain the main workflow, what changes from today, and the outcome users or downstream systems can rely on. Include important boundaries and the reason for consequential choices.>

<!-- guidance: Organize by feature topic, not criterion ID. Use a short decision table for roles, tiers, or other exact business choices. Add one useful example or behavior-level flow when it improves understanding; omit unused subsections. Mark unsettled choices as proposals linked to D-n. Internal mechanisms belong in the design. -->

## Acceptance Criteria

- [ ] **AC-1 <Short title>.** <A verifiable outcome for the feature topic above; refer to its heading or table for detail.>
- [ ] **AC-2 <Boundary or failure>.** <A concise check of an established boundary, permission, or failure outcome.>

<!-- guidance: Checks verify Proposed Behavior rather than repeating its explanation. Introduce no new rules, values, or decisions here. Preserve existing AC IDs during revisions. -->

## Decisions Needed

### D-1: <Question in business terms>

`Pending` · Owner: <name or role> · Blocks: <what waits on this>

| Option | What it means for users or the business |
|---|---|
| <Option A> | <Consequence> |
| <Option B> | <Consequence> |

**Recommendation:** <Option and why.>

<!-- conditional: Business choices affecting this request that the repository cannot settle; no criteria dependent on optional decisions. Use `[BLOCKER]` when implementation cannot start. Raise process or artifact questions in chat instead. -->

## Limitations and Assumptions

- <Accepted gap or business risk, and its effect on users or the business.>
- <Still-unverified business fact and consequence if false.>

<!-- conditional: Constraints, accepted gaps, risks, and unverified facts affecting behavior, scope, feasibility, or rollout; explain their consequences; omit when none remain. -->

## Technical Impact

<Name the affected systems and important changes. Explain any external commitment needed for approval, and link the technical design when required.>

<!-- guidance: Usually one short paragraph or at most five rows (Area | Change | Purpose). A design link must not replace context needed for approval. Essential public API notation is allowed here when the contract is being agreed; internal symbols, source paths, detailed schemas, and implementation instructions belong in the design. -->

## Artifact Plan

| Stage | Decision | Why / Trigger |
|---|---|---|
| `02-ux-designs/` | <decision> | <reason or trigger> |
| `02-designs/` | <decision> | <reason or trigger> |
| `03-tasks/` | <decision> | <reason or trigger> |
| `04-test-plans/` | <decision> | <reason or trigger> |
| `05-reviews/` | <decision> | <reason or trigger> |
| `06-releases/` | <decision> | <reason or trigger> |

<!-- guidance: This section is mandatory for every spec; decisions are `required`, `inline`, `not-needed`, and `defer`. Follow the spec-author skill's Artifact Plan confirmation in chat for unspecified document choices; do not copy the questionnaire here. A separate tasks document is optional. -->
<!-- guidance: Inline stages require a local Markdown link relative to the spec, such as [validation](#acceptance-criteria), resolving to exactly one heading; Acceptance Criteria suffice when no extra detail is needed. Use `required` for `02-designs/` when technical contracts or constraints must be agreed. -->

<!-- example row: | `04-test-plans/` | inline | Validate the rules in [Acceptance Criteria](#acceptance-criteria). | -->
<!-- guidance: `not-needed` needs a reason; `defer` needs a trigger and must be resolved before implementation for UX, design, tasks, or tests. One short line per reason; no prose after the table. -->

## Reconciliation

- <Latest revision's actual outcome for linked UX, design, tasks, and testing artifacts.>

<!-- conditional: Revisions with linked artifacts only. -->

## References

- <Request, plan, related spec, or policy source.>

<!-- guidance: At most five business sources; code locations belong in the design. Distinguish existing documents from planned paths. -->
