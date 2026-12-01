# CLAUDE.md

## AI SDLC Workspace

If `.ai-tooling.local.json` at the repository root sets `workspace_root`, the `.ai-dev/` and `docs/ai-sdlc/` paths below live in that folder (resolved against the repository root) instead of the repository.

## Core System Files

These files provide optional organizational context — read them if they exist, skip if absent:
- `.ai-dev/ARCHITECTURE.md` - how we build
- `.ai-dev/LEGAL.md` - how we handle data
- `.ai-dev/SECURITY.md` - how we protect things

When generating specs/plans or implementing features:
1. If `.ai-dev/` files are present, read the relevant ones first.
2. Check proposed changes against any constraints found.
3. Flag violations with file citations.
4. Include compliance/security verification in validation steps when constraints apply.
