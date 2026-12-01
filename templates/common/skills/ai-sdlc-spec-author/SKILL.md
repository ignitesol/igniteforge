---
name: ai-sdlc-spec-author
description: Draft or refine a feature specification in `docs/ai-sdlc/01-specs/` with clear scope, assumptions, and acceptance criteria before implementation.
---

# AI SDLC Spec Author

## Locate the AI SDLC workspace

- Read `.ai-tooling.local.json` at the repository root. If it sets `workspace_root`, resolve that path against the repository root (`~` is the home directory); that folder is the AI SDLC workspace. Otherwise the workspace is the repository root.
- Every `.ai-dev/`, `docs/ai-sdlc/`, `DESIGN.md`, and `tools/validate_ai_sdlc_artifacts.py` path in this skill is relative to the workspace. Source code, tests, and Git operations always stay in the repository.
- Repository paths inside `.ai-dev/ai-sdlc.local.json` are relative to the workspace.
- If the workspace has neither `docs/ai-sdlc/` nor `.ai-dev/`, do not create them. Tell the user the AI SDLC workspace was not found and ask them to run `igniteforge init`, adding `--workspace DIR` when the project keeps these files outside the repository.

## When to use

Use for new features, behavior changes, or ambiguous requests that need a written spec before coding.

## Reconciliation scope pattern

Scope widens by lifecycle phase. As the earliest authoring stage, this skill defines baseline intent; when revising an existing spec, it may update immediate downstream artifacts (`02-ux-designs/`, `02-designs/`, `03-tasks/`) and should avoid broader rewrites. If the revision impacts testing strategy, create a follow-up for `04-test-plans/` via the test-strategy stage.

## Document Size and Code Excerpt Policy

- Write for business reviewers. Aim for a spec a business owner can review in about 10 minutes: roughly 1,000 words for a large feature, a few hundred for a small one. This is a reading target, not a cap.
- Include information that helps a reviewer understand the feature or approve its behavior, scope, feasibility, risks, or trade-offs. Keep explanatory context and useful examples; move implementation instructions to the technical design. Optimize total spec-plus-design reading effort, not the spec word count alone.
- When a draft runs long, remove content that fails that test. Never shorten by compressing: no slashes between alternatives, no stacked parentheticals, one idea per sentence.
- Use plain language: sentences of about 25 words or fewer, active voice, and everyday words. Put the main point first in each section.
- Explain each rule once in Proposed Behavior; Acceptance Criteria are short checks of that explanation, not a second narrative. Keep source-code paths, internal symbols, and code citations in the technical design. Describe behavior in plain words.
- Write only about the change. Do not describe the document itself, its provenance, or what it does not authorize. Notes about the working environment, such as missing organizational documents or participant mappings, go in chat.
- Do not include complete source files, source excerpts, large code blocks, generated diffs, or long logs. Use a small example, table, or behavior-level diagram when it explains the change more clearly than prose.

## Document Structure

The spec is the business agreement: a business owner should be able to understand, decide, and approve it without technical knowledge. Internal architecture, algorithms, schemas, and implementation instructions belong in the technical design. External commitments that affect approval, such as compatibility, service limits, or an agreed integration contract, belong in the spec too: explain their effect in plain language and put any essential exact contract notation in Technical Impact. Summary, Current Behavior, Proposed Behavior, Acceptance Criteria, and Artifact Plan are mandatory; other sections are conditional. Small changes may keep each opening section to 1–2 bullets.

Use UI labels and business terms in the main explanation. Put essential endpoint, field, or status notation for an external commitment in Technical Impact; internal class names belong in the design. Give exact values in business terms ("at most 1,000 rows") and explain any unavoidable technical term in a few words. When a technical limit forces a choice the business must accept, state the choice and its effect in business terms, e.g. "an oversized download fails with an error rather than leaving invoices out."

1. **Review line:** when the reviewer must act, one sentence under the AI Metrics line, e.g. `**Business review:** decide D-1 and confirm the proposed behavior and acceptance criteria.`
2. **Summary:** Problem (business pain, 1–3 sentences), Goal (the outcome, not the solution), Who is affected (users/teams and what they will notice), and Non-goals (explicit exclusions).
3. **Current Behavior:** normally 3–6 bullets describing the situations users recognize today, including the problem. State only behavior confirmed by inspection; label illustrative example data. Describe what users see and do, not processing order, internal steps, or tool configuration. Use business terms, with no file paths, symbols, or code/policy citations.
4. **Proposed Behavior:** tell the before-and-after story, organized by meaningful feature topics rather than by criterion ID. Explain the main workflow, permissions and business rules, important boundaries, user-visible failures, and why consequential choices were made. Include one concrete example or a behavior-level `## Flow` diagram when it materially helps understanding; neither is mandatory. When a list is itself a business decision, such as tiers, roles, or which task may do what, use a short decision table. Do not invent statuses, permissions, limits, or defaults; identify unsettled business-visible choices as proposals and reference their D-n. State unchanged behavior only where the feature could plausibly break it. Internal retry, locking, reserved-identifier, and persistence mechanisms belong in the design; explain their observable guarantees here. Describe empty or failed screen states here when they are part of the requested experience, leaving component mechanics to the design.
5. **Acceptance Criteria:** a concise checklist with stable bold `AC-n` IDs and a short title. Each check states a verifiable outcome and refers to the relevant Proposed Behavior topic or table for detail. Cover the main outcome, material boundaries, permissions, and relevant failure cases without copying the explanation. Use "When <situation>, <outcome>" where useful, not as a mandatory sentence formula. Do not introduce rules, numbers, or decisions that the explanation has not established.
6. **Decisions Needed:** conditional business choices that change what gets built or accepted and cannot be settled by repository inspection. Use `### D-n: <question>`, status (`Pending` or `[BLOCKER]`), owner when known, what it blocks, options, consequences, and a recommendation. Do not claim pending proposals are approved or add unconditional criteria for them. Process and artifact-placement questions belong in chat.
7. **Limitations and Assumptions:** conditional constraints, accepted gaps, risks, and unverified facts that affect behavior, scope, feasibility, or rollout. Explain the consequence and any material trade-off. Keep algorithm and infrastructure instructions in the design.
8. **Technical Impact:** name the affected systems, the important kind of change, and any external commitment needed for approval. Usually a short paragraph or at most five rows; link the design when required. A design link alone must not replace context needed to understand or approve the feature. Exact public API notation is allowed here when the contract itself is being agreed; detailed schemas, internal symbols, and source paths stay in the design. Do not repeat Proposed Behavior.
9. **Artifact Plan**, necessary inline-stage detail, conditional **Reconciliation**, then at most five **References** to the request, related specs, policies, or other decision sources. Keep code inventories in the design.

If the change needs technical contracts or constraints to be agreed, set `02-designs/` to `required`, not `inline`, so they have a home outside the spec. Number criteria in reading order. Preserve IDs during revisions, even when reordered; never renumber or reuse removed IDs, including `D-n` decision IDs. When a requirement is dropped, delete its row and retire its ID; a rule that replaces it gets a new ID, even if it covers the same situation. Check downstream references when adding or retiring IDs.

For an `inline` stage, the obligation applies: link its guidance using `[text](relative/path.md#anchor)` or `[text](#anchor)` for this spec. Paths are relative to the spec directory and must stay inside the AI SDLC workspace. The anchor is the lowercase heading text with everything except letters, digits, underscores, spaces, and hyphens removed, then spaces replaced by hyphens (for example, `Validation and Rollout` becomes `validation-and-rollout`). It must match exactly one heading; duplicate matches fail validation. When `02-designs/` is `required`, an inline link may point to a section of the planned design document; links are checked when implementation starts, and the design author creates the linked section. Execution must read the linked section. It may point to Proposed Behavior or Acceptance Criteria if those already contain everything that stage needs. Add inline design, task, or validation detail only for missing information, such as test setup or evidence expectations; avoid sections restating criteria.

For `not-needed`, record why the stage adds no feature-specific obligation. For `defer`, name the trigger and resolve the decision before implementation when it concerns UX, design, tasks, or test planning; review/release decisions may wait for their trigger.

For `06-releases/`, use `not-needed` when standard deployment applies and there is no migration, data change, coordination, or rollback concern; use `inline` or `required` only when one of those concerns applies.

Keep each Artifact Plan reason to one short line, with no prose after the table. Users describe documents, not labels: "not required", "skip it", or "no separate document" means no standalone file. Choose `inline` when the stage's obligation still applies, and `not-needed` only when it does not, whatever wording the user used. Raise any remaining conflict between the user's artifact choices and these rules in chat.

## Artifact Plan confirmation

For a new spec, recommend the smallest document set that supports the decisions, reviews, and handoffs this feature needs. A separate tasks document is optional. For a small, straightforward change, start with spec only; require a technical design when technical contracts or constraints must be agreed. Keep other guidance in the spec or design unless a separate document serves a concrete review or handoff.

Honor artifact preferences already supplied by the user or established project rules. When any choices remain unspecified, present one short recommendation in chat, covering separate documents, guidance kept in existing documents, and stages with no additional work. Ask one confirmation question, for example:

> Recommended: a separate technical design, with implementation steps and testing guidance inside it; standard review and release process. No separate tasks or test-plan documents. Accept this, or change which documents you want?

Adapt that recommendation to the feature rather than using the example as a default. Explain any feature-specific UX, review, or release guidance it needs. Ask follow-up questions only when the answer could change the document set and cannot be inferred: whether UI needs a separate review, whether implementation needs coordination or handoffs, or whether migration and rollout need their own review. Do not make the user select `required`, `inline`, `not-needed`, or `defer`; translate their document and review choices into those labels using the rules above.

Wait for the answer before finalizing the Artifact Plan; business-spec drafting may continue meanwhile. Do not ask again for choices already supplied or confirmed. On revisions, preserve the existing plan unless scope or the user's preferences change; confirm only affected changes. If the user requests a provisional draft, delegates the choices, or the run is explicitly noninteractive, proceed with the recommendation and identify it as provisional or delegated in the chat or final summary, without claiming user confirmation. Keep the questionnaire out of the spec and its Decisions Needed section. Spec authoring does not create downstream documents merely because the plan recommends them; leave their creation to the corresponding stages unless separately requested. Saying which documents a feature should have, such as "we want a design, task list and test plan", sets the Artifact Plan; it is not a request to write them now. Write another document in this pass only when the user explicitly asks for it to be written now, and then follow that document's own skill.

## Repository Inspection Boundaries

- Start with tracked, project-owned source, tests, configuration, CI/deployment files, and relevant documentation. Prefer `git ls-files` or equally scoped file lists when available.
- Use focused path and pattern searches; do not perform unrestricted whole-repository reads for discovery.
- Exclude dependency, vendored, generated, compiled, build, cache, and coverage content by default, including `node_modules/`, `vendor/`, `.venv/`, `dist/`, `build/`, `.next/`, `coverage/`, cache directories, bundles, and source maps.
- Treat lockfiles and generated metadata as targeted evidence only; do not load them wholesale unless directly required.
- Inspect excluded paths only for a concrete task need or finding, and record why the inspection scope expanded.

## AI SDLC System Context

Read `.ai-dev/ai-sdlc.json` when present: checked-in system metadata containing logical participants. Optional `.ai-dev/ai-sdlc.local.json` supplies machine-local inspection paths. Missing mappings should produce explicit questions in chat, or an assumption in the spec only when it changes business behavior; they do not block current-repo work. Name relevant participants, ownership, interfaces, and coordination in the spec; keep local paths out. For UI work, describe the interaction and decide UX/Figma needs in the Artifact Plan. Create or update artifacts only in the current AI SDLC workspace unless explicitly asked otherwise.

## Workflow

1. Inspect the request, feature-related source/tests, and existing spec, UX, design, and task artifacts. Read relevant constraints from `.ai-dev/ARCHITECTURE.md`, `.ai-dev/LEGAL.md`, and `.ai-dev/SECURITY.md` when present. Inspect the implementation enough to confirm current user-visible behavior and the systems involved; leave tracing code paths, interfaces, and schemas to the technical design. Capture evidence for current behavior and decisions.
2. Ask business questions before drafting only when an unanswered question blocks a meaningful specification; label it `[BLOCKER]`. If the user requests a provisional draft, keep the blocker explicit. Put other business questions in Decisions Needed only if they meet its in-scope decision rule; do not ask for repository-discoverable facts. Separately, follow Artifact Plan confirmation above for unspecified document choices.
3. Use `docs/ai-sdlc/templates/feature-spec-template.md` to create `docs/ai-sdlc/01-specs/YYYY-MM-DD-<feature>.md`, or preserve an existing spec's filename when revising.
4. Establish the spec's `Artifact Plan` for every downstream stage (`02-ux-designs/` through `06-releases/`). This is mandatory for every spec. Use `required`, `inline`, `not-needed`, or `defer`, with a reason or future trigger. Include a completed `Artifact Plan` using the template's exact heading, columns, and stage names for downstream validation.
5. Apply the consolidation checks below. Reread the business layer as a non-technical reviewer: replace remaining jargon and confirm that every decision states its options, consequences, and owner. Before finishing, read Current Behavior and Proposed Behavior together: can a reviewer explain what changes and why? Remove implementation mechanics and repeated explanations; retain external commitments and context needed for approval. Check that Acceptance Criteria add verification, not a second narrative, and introduce no new requirements. Then present a short summary of what changes, who is affected, and the decisions needed, with the document link. If unanswered questions remain, offer to resolve them one by one before final review; do not repeat the spec in chat.

## Revision Consolidation and Reconciliation

- Integrate confirmed answers into business rules and limitations; remove stale assumptions, superseded text, duplicates, and resolved questions. Update Current Behavior to reflect the inspected state. Preserve every requirement, risk, and rationale that passes the inclusion test; route internal technical guarantees to the design; retain externally agreed guarantees in the spec. Flag contradictions rather than silently choosing a resolution.
- Route internal implementation detail surfaced during a revision to the design; reconcile business-visible choices and external commitments in the spec. When removing text, check linked artifacts for references to it.
- When adapting an existing spec to this structure, preserve AC IDs and reconcile any links to renamed headings, including inline Artifact Plan anchors. Do not break older linked artifacts merely to change the format.
- When a decision is resolved, fold its outcome into the affected rules and remove its `D-n` entry. Preserve available decision attribution next to consequential rules, e.g. `(decided D-1, YYYY-MM-DD, <owner>)` or `(confirmed YYYY-MM-DD, <owner>)`. Use only recorded dates/owners; distinguish user-confirmed decisions, proposals, and agent refinements. Version control can carry routine history; remove running decision/history tables, not provenance.
- When linked artifacts exist, check `02-ux-designs/`, `02-designs/`, and `03-tasks/`; update affected artifacts within scope or state explicitly unchanged. For `04-test-plans/`, record a follow-up when needed or why none is needed. Keep one latest-revision Reconciliation note, reporting actual actions. Omit it for revisions without linked artifacts; avoid broader lifecycle rewrites.

## Output requirements

Preserve existing frontmatter and author. On creation, use `git config user.name` plus `[<agent> / <model>]`; use the bracketed identifier alone if no git user is configured. Add that identity to contributors on revision. Use only known identities; never invent a model name.

Retain and update the compact AI Metrics line: revision starts at 1 and increments for substantive updates; artifacts counts distinct consulted files/documents/code paths; clarifications counts actual user exchanges in this session. Preserve related-artifact links.
