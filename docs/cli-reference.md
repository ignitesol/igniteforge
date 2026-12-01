# CLI Reference

Use the [README quick start](../README.md#quick-start) for your first project.
This reference covers direct commands, interactive menus, saved selections,
project updates, and validation.

After updating your checkout, rerun `./setup.sh` to install the `igniteforge`
command. The previous `ignite-dev-kit` command remains a compatibility alias
for existing scripts and editor settings.

Commands below operate on the selected target project. If `--target` is omitted,
a terminal session prompts for a directory; without a terminal, the current
directory is used.

**Sync behavior:** changed template-managed files are replaced with their
current templates. Existing `.ai-dev/` files are preserved. `--missing-only`
skips updates to existing template files. Every sync updates `.ai-tooling.json`
with the selected skills and current IgniteForge metadata, and adds missing
`.gitignore` rules for the installed skill directories and
`.ai-dev/ai-sdlc.local.json`.

## CLI Commands

`igniteforge` also exposes direct CLI operations. Point `--target` at the project you want to prepare:

```bash
igniteforge init --target /path/to/my-project
```

- In a TTY, opens an interactive init menu after the target path is resolved.
- Creates missing folders.
- Creates missing template files.
- Updates outdated managed files to the latest template content.
- Scaffolds repo-root AI SDLC docs under `docs/ai-sdlc/`.
- Preserves existing `.ai-dev/*` files and only seeds them when missing.

```bash
igniteforge init --missing-only
```

- Creates missing folders and template files.
- Preserves existing template content; the manifest and ignore rules still update.

```bash
igniteforge status
```

- Shows whether managed folders exist.
- Shows whether managed template files are `missing`, `present`, or `outdated`.
- Shows a `Next Action` hint based on current state.

```bash
igniteforge status --style minimal --no-color
```

- `--style pretty|minimal` controls output format.
- `--no-color` disables ANSI colors (useful for CI logs).
- Both options work with `init` and `status`.

## Dashboard TUI

Open the Dashboard from any directory after running `./setup.sh`:

```bash
igniteforge
```

For troubleshooting the installed launcher, run the underlying Python entry
point from the IgniteForge checkout:

```bash
.venv/bin/python setup_ai_tooling.py projects tui --ui questionary
```

Normal user workflows should use `igniteforge` so the update check and release status are included.

The Dashboard includes:

- `Open init tools`: run the same interactive capabilities as `init`, including skill selection, AI SDLC/core docs and tooling, AI SDLC context setup, sync everything, and status.
- `View status`: show registered projects in readable blocks with colored status labels.
- `Register project`: add a project path to the local dashboard registry.
- `Update project`: preview and apply IgniteForge updates to one registered project.
- `Remove missing project`: clean registry entries whose paths no longer exist.

Project status labels:

- `UP TO DATE`: the project manifest, recorded IgniteForge metadata, and managed files match the current IgniteForge.
- `ACTION NEEDED`: something changed and the project should be reviewed or updated.
- `MISSING PATH`: the registered project path no longer exists on this machine.

When a project shows `ACTION NEEDED`, the `Needs:` line explains why. Common reasons include a changed IgniteForge commit, a version change, missing managed files, outdated managed files, or an old/missing manifest.

## CLI Options

| Command/Option | Applies To | Description | Default |
| --- | --- | --- | --- |
| `init` | command | Create missing managed folders/files and update outdated managed files. | n/a |
| `status` | command | Report folder/file state and show next action. | n/a |
| `--target DIR` | `init`, `status` | Target project directory. Prompts interactively if omitted in a TTY. | cwd |
| `--missing-only` | `init` | Create missing template files and preserve existing template content; the manifest and ignore rules still update. | disabled |
| `--skills SCOPE` | `init`, `status` | Skill scope: `all`, `none`, or comma-separated skill names. | Saved selection, otherwise `all` |
| `--select-skills` | `init` | Launch interactive skill selector and persist the choice. | disabled |
| `--skills-location repo\|global` | `init`, `status` | Install skills in the repo or in per-user global skill folders. `init` saves the choice in `.ai-tooling.local.json`. | Saved choice, otherwise `repo` |
| `--workspace DIR` | `init`, `status` | Folder for `.ai-dev/`, `docs/ai-sdlc/`, and `tools/`. Relative paths resolve against the repo root. `init` saves the choice; pass the repo root to restore the default. | Saved choice, otherwise the repo root |
| `--style pretty\|minimal` | `init`, `status` | Choose output style. | `pretty` |
| `--no-color` | `init`, `status` | Disable ANSI colors in output. | disabled |
| `--json` | `status` | Print machine-readable status for editor integrations. | disabled |
| `projects status --json` | project registry | Print the complete multi-project dashboard for editor integrations. | disabled |
| `projects remove --target DIR` | project registry | Remove a local registry entry without changing project files. | n/a |
| `system map-local-repo --repo-id ID --path DIR` | current project | Map an admin-defined participant to an ignored machine-local checkout path. | n/a |
| `system add-participant --repo-id ID --role ROLE --confirm-admin-change` | current project | Admin-only checked-in system membership change requiring explicit confirmation. | n/a |
| `-h`, `--help` | global + subcommands | Show help for the CLI or a subcommand. | n/a |

## Selective Skill Install

`init` reuses the saved skill selection, or starts with all skills for a new
project. You can control which skills are installed:

```bash
# Install only specific skills
igniteforge init --skills security-best-practices

# Install no skills (core files only)
igniteforge init --skills none

# Explicitly install all skills
igniteforge init --skills all

# Launch interactive selector
igniteforge init --select-skills
```

### Interactive Init Menu

When running `init` in a TTY without `--skills` or `--select-skills`, the tool opens an interactive menu after the target path is resolved. From that menu you can:

- sync `Skills` only
- sync `AI SDLC/core docs and tooling` only
- configure `AI SDLC system metadata/local paths`
- `Configure locations` for global skills or an external workspace
- `Sync everything`
- `Run status`
- `Exit tool`

The `Skills` path has its own submenu so you can sync the current saved selection, change the selection, return to the main menu, or exit the tool.

`Exit tool` ends the CLI process and returns control to the shell that launched it; it does not force-close the terminal window itself.

AI SDLC system setup is an explicit menu option, not part of the default init flow. The checked-in `.ai-dev/ai-sdlc.json` file stores only logical system participants and can be copied across repos. Optional machine-local checkout paths live in `.ai-dev/ai-sdlc.local.json`, which is ignored by git and is used only when available.

### First-Run Skill Selection

On the first interactive run (no `.ai-tooling.json` manifest), the `Skills` menu starts from the default `all skills` scope until you choose and save a narrower selection.

To bypass the init menu, use `--skills all` or `--skills none`. Supply
`--target DIR` as well to avoid a directory prompt in terminal sessions.

### Manifest

Selected skills are persisted in `.ai-tooling.json` at the project root. Subsequent `init` and `status` runs use this manifest automatically. CLI flags (`--skills`, `--select-skills`) override the manifest.

IgniteForge adds `.gitignore` entries only for the exact skill directories it
installs. It does not ignore an entire tool's skills folder or change the Git
index, so project-owned skills remain under the project's control.

To change the selection, run `igniteforge init --select-skills`. Removing
`.ai-tooling.json` resets the saved selection; a later interactive `init` starts
from the main menu with all skills selected by default.

### Scope in `status`

`status` respects the same skill scope as `init`:

```bash
# Check status for only selected skills
igniteforge status --skills security-best-practices

# Status uses manifest scope by default when .ai-tooling.json exists
igniteforge status
```

Intentionally skipped skills are not reported as missing when the manifest is active.

### Non-Destructive Removal

When a skill is removed from the selection, the tool stops managing and reporting it but does **not** delete previously synced files. This is intentional — pruning support may be added in a future release.

The former `ai-sdlc-design-review` and `ai-sdlc-ux-design-review` names remain
valid in saved selections and `--skills`. IgniteForge records their new names,
`ai-sdlc-design-author` and `ai-sdlc-ux-handoff-author`, on the next sync. A full
sync removes old skill folders only when they exactly match the shipped files
and are not tracked by Git. Edited or tracked folders are reported and kept for
manual review. `--missing-only` keeps all existing old folders.

## Keeping AI Files Out of the Repository

By default every managed file lives in the target repository. Two independent
options move them elsewhere. Choose them with the flags below or with
**Configure locations** in the interactive init menu. Both are per-developer
choices saved in `.ai-tooling.local.json`, which IgniteForge adds to
`.git/info/exclude`, and reused by later `init`, `status`, and
`projects update` runs. Because the file is never committed, each developer
runs the command once per checkout. Until then, skills stop and ask instead of
creating AI SDLC files in the repo, and the artifact validator explains how to
point `--root` at the workspace.

```bash
# Install skills in per-user folders instead of .github/.codex/.claude.
igniteforge init --target /path/to/my-project --skills-location global

# Keep .ai-dev/, docs/ai-sdlc/, and tools/ in a separate folder.
igniteforge init --target /path/to/my-project --workspace ../my-project-ai-docs
```

**Global skills.** Skills are installed in `~/.claude/skills/` (or
`$CLAUDE_CONFIG_DIR/skills/`) for Claude and `~/.agents/skills/` for Codex and
GitHub Copilot, which both read that folder. One copy serves every project on
the machine, so the most recent sync wins. The repo receives no `.github/`,
`.codex/`, or `.claude/` files and no skill ignore rules.

**External workspace.** `.ai-dev/`, `docs/ai-sdlc/`, `DESIGN.md`, and
`tools/validate_ai_sdlc_artifacts.py` are created in the workspace folder with
the usual layout, and the `.ai-dev/ai-sdlc.local.json` ignore rule goes in the
workspace's `.gitignore`. The folder can be its own Git repository shared by
the team. Skills read `workspace_root` from `.ai-tooling.local.json` to find
it. `.ai-tooling.json` is also added to `.git/info/exclude` in this mode; if it
is already tracked, run `git rm --cached .ai-tooling.json`.
`.github/copilot-agent.yml` is not installed in this mode because its context
paths must be inside the repo.

With both options, the repo contains only the two excluded `.ai-tooling` files.

Changing either setting does not move or delete existing files. `init` prints
a note when IgniteForge skills or docs remain in the old location so you can
move or remove them yourself.

## Project Registry Commands

The local registry is stored beside the IgniteForge setup script in
`.dev-kit-registry.local.json`. Registration records a project path; it does
not scaffold the project.

| Command | Purpose |
| --- | --- |
| `igniteforge projects register --target DIR` | Register a local project. |
| `igniteforge projects list` | List registered projects. |
| `igniteforge projects status` | Show health and update reasons for registered projects. |
| `igniteforge projects status --json` | Print the dashboard as JSON. |
| `igniteforge projects update --target DIR` | Preview an update and ask before applying it. |
| `igniteforge projects update --all` | Preview and confirm updates for all registered projects with existing paths. |
| `igniteforge projects remove --target DIR` | Remove a registry entry without deleting project files. |

`projects update --yes` applies the previewed update without prompting. The
terminal dashboard is also available with `igniteforge projects tui`.

## AI SDLC Context

Context setup is optional and separate from normal scaffolding. In the init
menu, choose **AI SDLC system metadata/local paths** to configure:

- `.ai-dev/ai-sdlc.json`: shared logical participants and their roles. Keep this
  portable definition in version control.
- `.ai-dev/ai-sdlc.local.json`: machine-local checkout paths for those
  participants. This file is ignored by Git.

Map an existing participant to a local checkout with:

```bash
# Replace the participant ID and paths with values from your system.
igniteforge system map-local-repo \
  --target /path/to/my-project \
  --repo-id api \
  --path /path/to/api
```

Adding a participant changes the shared system definition. The admin operation
requires `--repo-id`, `--role`, and `--confirm-admin-change`; use
`igniteforge system add-participant --help` for the complete syntax.

## Validation

### Project Constraints

Run the system-file validator from the **IgniteForge checkout**, pointing
`--root` at the target project:

```bash
# Validate the completed guidance in another repository.
.venv/bin/python tools/validate_system_files.py --root /path/to/my-project
```

The validator is part of the IgniteForge checkout and is not copied into target
projects. It fails when required files or sections are missing or TODO markers
remain.

### Feature Artifacts

The artifact validator is installed in target projects. Run it from the
**AI SDLC workspace root** before implementation from a task document, technical design, or spec:

```bash
# Replace the sample filename with your feature's actual task document.
python3 tools/validate_ai_sdlc_artifacts.py \
  --root . \
  --task-doc "docs/ai-sdlc/03-tasks/YYYY-MM-DD-your-feature.md" \
  --mode implement
```

Choose exactly one of `--task-doc`, `--design-doc`, or `--spec-doc`; all accept a workspace-local document path. See the [implementation entry rules and command examples](../templates/root/docs/ai-sdlc/README.md#implementation-entry-and-progress) and [Artifact Plan definitions and inline-link rules](../templates/root/docs/ai-sdlc/README.md#per-feature-artifact-plan) for prerequisites, validation failures, and progress tracking.

## Repository Inspection Scope

Synced AI SDLC and security skills default to tracked, project-owned source and
configuration. They exclude dependency, vendor, build, generated, cache, and
coverage trees unless a concrete task or finding requires expansion.

Rerun `igniteforge init` with the project's saved skill selection to receive
updated managed guidance.

## Updating IgniteForge

The installed launcher checks for checkout updates in interactive terminal
sessions and asks before pulling available updates. After updating the
checkout, rerun `./setup.sh` to refresh dependencies. Sync target projects
separately to apply changed templates.

Release version changes are reserved for the reviewed
[maintainer release process](releasing.md).
