---
name: ai-sdlc-system-files-initializer
description: Generate customized `.ai-dev/ARCHITECTURE.md`, `.ai-dev/LEGAL.md`, and `.ai-dev/SECURITY.md` content by inspecting the codebase and interviewing the team.
---

# AI SDLC System Files Initializer

## Locate the AI SDLC workspace

- Read `.ai-tooling.local.json` at the repository root. If it sets `workspace_root`, resolve that path against the repository root (`~` is the home directory); that folder is the AI SDLC workspace. Otherwise the workspace is the repository root.
- Every `.ai-dev/`, `docs/ai-sdlc/`, `DESIGN.md`, and `tools/validate_ai_sdlc_artifacts.py` path in this skill is relative to the workspace. Source code, tests, and Git operations always stay in the repository.
- Repository paths inside `.ai-dev/ai-sdlc.local.json` are relative to the workspace.
- If the workspace has neither `docs/ai-sdlc/` nor `.ai-dev/`, do not create them. Tell the user the AI SDLC workspace was not found and ask them to run `igniteforge init`, adding `--workspace DIR` when the project keeps these files outside the repository.

## When to use

Use immediately after the IgniteForge bootstrap step creates `.ai-dev/` files (or whenever those files contain TODO placeholders) to replace skeleton templates with organization-specific constraints.

## Document Size and Code Excerpt Policy

- Default to brief, decision-oriented documents: 3-6 bullets per section is usually enough; expand only when risk, ambiguity, production impact, or handoff needs justify it.
- Omit optional or conditional sections that do not add decision value; write `N/A - <reason>` only when an expected section would otherwise look accidentally missing.
- Reference implementation details by file path, symbol name, or short behavior summary instead of copying source code.
- Do not include complete source files, large code blocks, generated diffs, or long logs in `.ai-dev/` system files.
- Use fenced code blocks only for short essential excerpts or commands; keep code excerpts to 12 lines or fewer and prefer inline code for identifiers and commands.

## Repository Inspection Boundaries

- Start with tracked, project-owned source, tests, configuration, CI/deployment files, and relevant documentation. Prefer `git ls-files` or equally scoped file lists when available.
- Use focused path and pattern searches; do not perform unrestricted whole-repository reads for discovery.
- Exclude dependency, vendored, generated, compiled, build, cache, and coverage content by default, including `node_modules/`, `vendor/`, `.venv/`, `dist/`, `build/`, `.next/`, `coverage/`, cache directories, bundles, and source maps.
- Treat lockfiles and generated metadata as targeted evidence only; do not load them wholesale unless directly required.
- Inspect excluded paths only for a concrete task need or finding, and record why the inspection scope expanded.

## AI SDLC System Context

- Before writing constraints, inspect `.ai-dev/ai-sdlc.json` when it exists; it is checked-in system metadata containing only logical participants.
- Read optional machine-local paths from `.ai-dev/ai-sdlc.local.json` when present and document this repo's local constraints plus any cross-repo assumptions that affect implementation.
- Use local paths only for optional cross-repo inspection; missing local paths should produce explicit assumptions or questions, not block current-repo constraint initialization.
- Child repos own their detailed architecture, legal, and security constraints; do not overwrite another repo's `.ai-dev/` files unless explicitly asked.

## Workflow

1. Validate the baseline structure manually: confirm `.ai-dev/ARCHITECTURE.md`, `.ai-dev/LEGAL.md`, and `.ai-dev/SECURITY.md` exist, retain their required headings, and clearly show any remaining TODO placeholders.
2. Inspect representative tracked manifests, entrypoints, source paths, and configuration to detect stack and patterns within the repository inspection boundaries.
3. Interview the user to confirm detected patterns and fill policy gaps.
4. Generate concrete rules in `.ai-dev/ARCHITECTURE.md`, `.ai-dev/LEGAL.md`, and `.ai-dev/SECURITY.md`.
5. Re-check the three `.ai-dev/` files and report any remaining TODO markers or missing required sections.

## Inspection Checklist

Collect evidence from the codebase before writing constraints:

- Language/framework signals: `package.json`, `requirements*.txt`, `pyproject.toml`, `go.mod`, lockfiles.
- Data/storage signals: DB clients, ORM config, migrations, connection strings.
- API/auth signals: middleware, token/session usage, gateway conventions.
- Security signals: secrets manager usage, encryption/TLS settings, rate limits, tenancy controls.

Cite representative file paths for each major generated rule.

## Interview Questions

### Architecture
- Primary languages and approved frameworks?
- Default database(s) and migration standards?
- Monolith vs microservices guidance?
- CI/CD and deployment constraints?

### Legal
- Do you handle PII or regulated data?
- Which compliance frameworks apply (GDPR, CCPA, HIPAA, SOC2)?
- Multi-tenant isolation requirements?
- Data retention and deletion requirements?
- Third-party AI provider restrictions?

### Security
- Authentication model (JWT, OAuth, sessions)?
- Authorization model (RBAC/ABAC) and ownership?
- Secrets storage and rotation standards?
- Encryption requirements at rest and in transit?
- Threat-modeling triggers and security review owners?

## Output Requirements

- Replace template TODO markers with concrete constraints.
- Include specific ✅ required and ❌ prohibited patterns.
- Keep headings intact so validator checks stay stable.
- Keep rules realistic to current implementation and policy.
- Leave explicit TODO items only when information is unavailable, and label the owner.

## Completion Criteria

- The three `.ai-dev/` files retain their required headings and have no unresolved TODO markers that block downstream planning.
- `.ai-dev/ARCHITECTURE.md`, `.ai-dev/LEGAL.md`, `.ai-dev/SECURITY.md` contain organization-specific constraints.
- Generated content includes concrete examples and clear escalation expectations.
