# .ai-dev/ Operational Constraints

These files are operational constraints consumed by AI tooling. They are not optional documentation.

## Files

- `ARCHITECTURE.md`: How we build (languages, frameworks, data, deployment patterns).
- `LEGAL.md`: How we handle data (classification, minimization, residency, model constraints).
- `SECURITY.md`: How we protect systems (authn/z, isolation, secrets, encryption, testing).
- `ai-sdlc.json`: Optional checked-in system metadata containing only logical participants.
- `ai-sdlc.local.json`: Optional local-only participant repo paths for this machine; keep it out of git.

## AI SDLC Context

Interactive setup has an explicit AI SDLC context action:

- Create or update checked-in system participants in `.ai-dev/ai-sdlc.json`.
- Add selected participants from that checked-in list to `.ai-dev/ai-sdlc.local.json` with machine-local paths.

The checked-in file is not repo-specific and can be copied across repos. Optional local checkout paths belong in `.ai-dev/ai-sdlc.local.json`; rerun interactive `igniteforge init` and choose the AI SDLC context action when you want agents to inspect sibling repos on this machine.

## Initialization

After running `igniteforge init`, `ARCHITECTURE.md`, `LEGAL.md`, and `SECURITY.md` contain minimal structure only (section headers and guidance comments).

To generate customized content:

1. Run the `ai-sdlc-system-files-initializer` skill.
2. Confirm detected stack details and answer compliance/security questions.
3. Review generated constraints and commit the updates.

## Validation

Run before spec/plan generation. The validator ships with IgniteForge and is
not copied into this project, so run it from your IgniteForge checkout:

```bash
.venv/bin/python tools/validate_system_files.py --root /path/to/this-project
```

Validation fails when required sections are missing or `TODO` markers remain.

## Usage

- Planning agents should read relevant files before proposing designs.
- Implementation agents should check constraints before code changes.
- Review agents should cite constraints when flagging violations.

## Maintenance

Update these files when:
- Architecture standards change.
- Compliance requirements change.
- Security controls change.
- Planning expectations evolve.

Every improvement here improves every downstream AI-assisted change.
