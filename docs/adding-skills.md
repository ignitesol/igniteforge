# Adding Skills

Follow [CONTRIBUTING.md](../CONTRIBUTING.md) for the development workflow,
licensing requirements, and pull-request checks.

## Template Layout

Shared files under `templates/common/` are copied into each managed assistant
folder: `.github`, `.codex`, and `.claude`. Tool-specific files under
`templates/.github/`, `templates/.codex/`, and `templates/.claude/` override
shared files at the same relative path.

Templates under `templates/root/` are copied directly into the target project
root. Existing target files under `.ai-dev/` are seeded only when missing.

## Add a Skill

1. Create `templates/common/skills/<skill-name>/SKILL.md` and any supporting
   resources the skill needs.
2. Add assistant-specific metadata under:
   - `templates/.codex/skills/<skill-name>/agents/openai.yaml`
   - `templates/.claude/skills/<skill-name>/agents/claude.yaml`
   - `templates/.github/skills/<skill-name>/agents/github.yaml`
3. Update the [Available Skills](../README.md#available-skills) table and any
   relevant lifecycle guidance.
4. Describe the user-facing addition and any compatibility impact in the pull
   request.

## Validate in a Temporary Project

Run from the IgniteForge checkout. Replace `your-skill-name` with the new
skill's directory name:

```bash
# Use a temporary target so validation does not scaffold this repository.
igniteforge_sample_project=$(mktemp -d)
.venv/bin/python setup_ai_tooling.py init \
  --target "$igniteforge_sample_project" --skills your-skill-name
.venv/bin/python setup_ai_tooling.py status \
  --target "$igniteforge_sample_project" --skills your-skill-name
```

Inspect the generated skill files and metadata for all three assistant folders.
Run the [contribution checks](../CONTRIBUTING.md#development-workflow) before
requesting review, including the complete Python suite.
