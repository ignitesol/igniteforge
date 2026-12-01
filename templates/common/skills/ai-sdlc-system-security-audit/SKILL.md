---
name: ai-sdlc-system-security-audit
description: Run a security audit at system, participant, or repository scope by applying the security-best-practices skill to selected repos and consolidating prioritized findings into one report.
---

# AI SDLC System Security Audit

## Locate the AI SDLC workspace

- Read `.ai-tooling.local.json` at the repository root. If it sets `workspace_root`, resolve that path against the repository root (`~` is the home directory); that folder is the AI SDLC workspace. Otherwise the workspace is the repository root.
- Every `.ai-dev/`, `docs/ai-sdlc/`, `DESIGN.md`, and `tools/validate_ai_sdlc_artifacts.py` path in this skill is relative to the workspace. Source code, tests, and Git operations always stay in the repository.
- Repository paths inside `.ai-dev/ai-sdlc.local.json` are relative to the workspace.
- If the workspace has neither `docs/ai-sdlc/` nor `.ai-dev/`, do not create them. Tell the user the AI SDLC workspace was not found and ask them to run `igniteforge init`, adding `--workspace DIR` when the project keeps these files outside the repository.

## When to use

Use when the user asks for a system-level, cross-repo, participant-level, or repository-level security audit that should consolidate findings across one or more repos.

Do not use for general secure coding guidance inside a single implementation task unless the user asks for an audit or report.

## Relationship to Security Best Practices

This skill is an orchestrator. For each selected repository, apply the `security-best-practices` skill workflow to identify languages, frameworks, relevant references, and repo-specific findings. Do not duplicate or replace that skill's language/framework guidance.

Use this skill for:

- deciding audit scope from AI SDLC system metadata and user intent;
- inspecting multiple participant repos when local paths are available;
- normalizing findings from each repo into one system-level view;
- identifying cross-repo risks such as trust-boundary gaps, inconsistent auth assumptions, secret propagation, insecure integration contracts, or missing ownership.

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

- Inspect `.ai-dev/ai-sdlc.json` when it exists; it is checked-in system metadata containing only logical participants.
- Read optional machine-local paths from `.ai-dev/ai-sdlc.local.json` when present.
- Never assume all participants must be audited by default. Audit only the current repo unless the user explicitly asks for system scope, names participants, or confirms a broader scope.
- Missing local paths should produce explicit assumptions or questions. Do not fabricate repository context.
- Create or update the consolidated audit report in the current AI SDLC workspace unless the user explicitly requests another location.

## Scope Selection

1. Determine requested scope:
   - `repo`: audit only the current repository.
   - `participant`: audit named participants or the current participant and directly related participants.
   - `system`: audit selected participants from `.ai-dev/ai-sdlc.json`; ask before expanding to every participant.
2. If the user asks for system scope and no `.ai-dev/ai-sdlc.json` exists, explain that no system participant metadata is configured and proceed with the current repo only unless the user provides paths.
3. If `.ai-dev/ai-sdlc.local.json` is missing or incomplete, list participants that cannot be inspected and continue only with reachable repos after confirming assumptions when needed.
4. Prefer relative paths from local config exactly as recorded, resolved from the AI SDLC workspace root.

## Audit Workflow

1. Establish scope and reachable repo paths.
2. For each reachable repo:
   - inspect its language/framework markers within the repository inspection boundaries;
   - apply the `security-best-practices` workflow and relevant references under the same boundaries;
   - capture findings with file paths, line numbers, severity, impact, evidence, and remediation.
3. Inspect cross-repo contracts when more than one repo is in scope:
   - authentication and authorization handoffs;
   - API input/output validation boundaries;
   - secret ownership and propagation;
   - webhook, queue, cron, and event trust assumptions;
   - deployment/runtime configuration mismatches.
4. Deduplicate equivalent findings, but preserve every affected repo and owner.
5. Prioritize by exploitability, blast radius, data sensitivity, internet exposure, and whether the issue crosses repo boundaries.

## Report Format

Write a consolidated Markdown report named `security-system-audit-report.md` by default, or use the user-provided path.

The report should include:

- Executive summary.
- Scope and assumptions, including audited participants and skipped participants.
- Critical findings, high findings, medium findings, low findings, and informational notes.
- Cross-repo/system findings before isolated repo findings when severity is equal.
- Per-finding ID, severity, affected participants, evidence with line numbers, impact, and remediation.
- Per-repo summary table.
- Open questions and local-path gaps.

Also summarize the highest-priority findings directly to the user and include the report path.

## Fixes

Do not start broad fixes immediately after producing the audit. Ask the user which finding to fix first. When fixing, handle one finding or tightly related finding group at a time and follow the owning repo's normal test and commit practices.
