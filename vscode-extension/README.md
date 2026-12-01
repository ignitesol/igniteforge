# IgniteForge

VS Code companion and guided first-run installer for IgniteForge.

The extension runs the existing IgniteForge CLI from the open workspace root. It does not reimplement template, status, or sync logic in TypeScript.

## Features

- Show current IgniteForge status in the VS Code status bar.
- Detect a missing IgniteForge installation and guide the user through prerequisites, cloning `main`, and running `setup.sh` with explicit consent and visible logs.
- Repair the extension-managed installation when its command connection needs to be restored.
- Run `IgniteForge: Show Status` from the command palette.
- Run workspace initialization and missing-file sync actions.
- Open `docs/ai-sdlc/README.md`.
- Browse `docs/ai-sdlc/` from the IgniteForge activity bar view.
- Open generated IgniteForge pages in the editor area:
  - Project Dashboard
  - Current Project readiness
  - IgniteForge Cheatsheet
  - Features Table
  - AI SDLC Context
- Browse feature-level AI SDLC docs and open each Markdown file as a normal VS Code editor tab.
- Show Figma prompt packs and UX design handoffs as separate feature-table stages.
- Launch Codex or Claude to create or refresh the project-level `DESIGN.md`.
- Open a terminal already pointed at the workspace root with `igniteforge` ready to run.

## IgniteForge Activity Bar

The IgniteForge activity bar contains three sections:

| Section | Purpose |
| --- | --- |
| Pages | Generated pages for the project dashboard across registered repositories and current workspace. |
| Features | Feature-level rows inferred from markdown files under `docs/ai-sdlc/`. |
| AI SDLC | Raw file browser for the `docs/ai-sdlc/` directory. |

## Getting Started

The Getting Started page is the first entry point when `igniteforge` is unavailable. It checks Git, Python 3, and Bash; explains the exact repository, branch, install location, and setup script effects; then asks for confirmation before cloning or executing anything.

By default, the extension clones the `main` branch of
`https://github.com/ignitesol/igniteforge.git` into VS Code's extension
global-storage directory. After `setup.sh` succeeds, the extension points
directly to the checkout's `.venv` Python and `setup_ai_tooling.py`, so VS Code
does not depend on shell PATH refreshes.

The public repository can be cloned over HTTPS without organization credentials.
To reuse an existing checkout, set `igniteforge.command` and
`igniteforge.commandArgs` as shown under [Prerequisites](#prerequisites). Repair uses
`git pull --ff-only`, reruns setup, and refuses to continue when the managed
checkout has local changes.

Installing IgniteForge and initializing the current project are separate confirmed actions. The extension never silently runs repository code or modifies an open project.

## Project Dashboard

The Project Dashboard provides the command-prompt dashboard capabilities inside VS Code while keeping the CLI available. It can:

- Show health, versions, file drift, and update reasons across all registered projects.
- Search and filter projects by health, with repositories grouped by AI SDLC system.
- Register a project with VS Code's folder picker.
- Preview and apply an update to one project or all projects.
- Remove registry entries whose project paths no longer exist without deleting project files.
- Open a registered project in a new VS Code window.

The extension delegates these operations to `igniteforge`; project update rules remain implemented in the Python CLI.

## Current Project

The Current Project page focuses on the open workspace. It reports whether `ARCHITECTURE.md`, `LEGAL.md`, `SECURITY.md`, and root-level `DESIGN.md` contain completed project guidance or remain untouched templates with TODO markers, placeholders, or missing sections.

Interactive project configuration is available only from the Current Project page. It opens a terminal for changing skill selection and AI SDLC system setup in the active workspace.

System membership from `.ai-dev/ai-sdlc.json` is shown as admin-managed checked-in metadata. The normal developer action maps those predefined participants to local checkout folders in ignored `.ai-dev/ai-sdlc.local.json`. Adding a new checked-in participant is separated behind explicit admin warnings and confirmation so local mapping cannot silently change the shared system definition.

The page also exposes project update, assistant-based system-file initialization, root-level `DESIGN.md` creation or refresh, AI SDLC navigation, selected skill scope, and managed-file health.

## Cheatsheet

The project-aware Cheatsheet page provides copy-ready CLI commands and assistant prompts, the AI SDLC lifecycle with artifact folders and skill names, guidance for choosing an appropriate amount of process, `.ai-dev` file responsibilities, and the safe companion-repository mapping recipe. Skills enabled by the current project's manifest are marked in the lifecycle table.

The Features Table groups documents by the `feature` value in markdown front matter across:

- `01-specs`
- `02-ux-designs` Figma prompt packs
- `02-ux-designs` UX design handoffs
- `02-designs`
- `03-tasks`
- `04-test-plans`
- `05-reviews`
- `06-releases`

The stage column is read from front matter, so values like `spec`, `figma-prompt-pack`, `ux-design`, `design`, `tasks`, `test-plan`, `review`, `pr-review`, and `release` are mapped into the table. Figma prompt packs and UX design handoffs appear as separate columns even though both live under `02-ux-designs`. If older docs do not have front matter, the extension falls back to the filename and folder.

If multiple revisions exist for the same feature and stage, the extension shows the latest artifact, preferring front matter `date` and `revision`.

## Prerequisites

- VS Code 1.90 or newer.
- Node.js 22 or newer and npm for extension development and packaging.
- Git with network access to GitHub.
- Python 3.11 or newer with `venv` support.
- Bash for the reviewed `setup.sh` installer.
- A target repo opened in VS Code when initializing project tooling.

If VS Code cannot find `igniteforge`, set:

```json
{
  "igniteforge.command": "/absolute/path/to/igniteforge/.venv/bin/python",
  "igniteforge.commandArgs": ["/absolute/path/to/igniteforge/setup_ai_tooling.py"]
}
```

## Development

From this folder:

```bash
npm install
npm run compile
```

To test in VS Code:

1. Open this repository.
2. Open the `vscode-extension/` folder in the Extension Development Host.
3. Open a seeded target repo in that host.
4. Run `IgniteForge: Show Status`.

## Packaging

Build a VSIX package:

```bash
npm install
npm run package
```

The package command creates a file like:

```text
ignite-forge-2026.5.15-v102151.vsix
```

`npm run package` preserves the reviewed VSIX version while packaging. VS Code requires SemVer-compatible extension versions, so the VSIX uses `YYYY.M.D-vHHMMSS` even though IgniteForge releases use `YYYY.MM.DD.HHMMSS`.

## Settings

| Setting | Default | Purpose |
| --- | --- | --- |
| `igniteforge.command` | `igniteforge` | Executable used to run IgniteForge from the workspace root. |
| `igniteforge.commandArgs` | `[]` | Fixed arguments passed before each IgniteForge command. |
| `igniteforge.statusArgs` | `["status", "--json", "--no-color"]` | Arguments used when refreshing status. |
| `igniteforge.bootstrapRepository` | `https://github.com/ignitesol/igniteforge.git` | Repository cloned by guided installation. |
| `igniteforge.bootstrapBranch` | `main` | Branch cloned and updated by guided installation. |

If you configured an earlier build, use the `igniteforge.*` prefix for your
settings and for command IDs in custom keybindings and scripts.

## Command Behavior

All commands run with the open workspace root as `cwd`.

| Command | CLI call |
| --- | --- |
| `IgniteForge: Show Status` | `igniteforge status --json --no-color` |
| `IgniteForge: Initialize Workspace` | `igniteforge init --no-color` |
| `IgniteForge: Sync Missing Files` | `igniteforge init --missing-only --no-color` |
| `IgniteForge: Refresh Views` | refreshes the VS Code tree views and status bar |
| `IgniteForge: Open Terminal` | opens a terminal and sends `igniteforge` |
| `IgniteForge: Open Project Dashboard` | `igniteforge projects status --json --no-color` |
