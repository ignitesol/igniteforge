# VS Code Extension Distribution

This document describes how to build and distribute the IgniteForge extension
using a VSIX file. The package and VSIX filenames retain their existing
compatibility identifiers.

## Audience

- IgniteForge maintainers who build and publish the extension package.
- Users who install the extension into VS Code.

## Maintainer Workflow

Build the extension from the IgniteForge repository:

```bash
cd vscode-extension
npm ci
npm run package
```

The package command uses the already reviewed manifest version and creates a
versioned file, for example:

```text
ignite-forge-2026.5.15-v102151.vsix
```

Attach the reviewed VSIX to the corresponding public GitHub release. VS Code
Marketplace publication is not part of the initial release. Keep generated
`.vsix` files out of source control.

## Versioning

- IgniteForge releases use `YYYY.MM.DD.HHMMSS`, for example `2026.05.15.102151`.
- VSIX manifests must stay SemVer-compatible, so the extension uses the equivalent `YYYY.M.D-vHHMMSS`, for example `2026.5.15-v102151`.
- Extension releases are not yet automated. Before distribution is approved,
  extend the reviewed release process to update the extension manifests and
  validate and attach the artifact after merge.
- `npm run package` preserves the reviewed manifest version while packaging.
- Publish the VSIX filename, checksum, and release notes with the corresponding
  public release.

## User Installation

Users can install the VSIX through VS Code:

1. Open VS Code.
2. Open the command palette.
3. Run `Extensions: Install from VSIX...`.
4. Select the shared `.vsix` file.
5. Reload VS Code if prompted.

Users can also install from the command line:

```bash
code --install-extension ignite-forge-2026.5.15-v102151.vsix
```

## User Prerequisites

Users need Git with network access to GitHub, Python 3.11 or newer with `venv`,
and Bash. Maintainers building the extension also need Node.js 22 or newer and
npm. The extension's Getting Started page checks user prerequisites, clones the
public `main` branch into managed storage, runs `setup.sh`, and connects VS Code
to the isolated IgniteForge environment.

Every clone and setup action requires explicit confirmation and keeps its logs visible. Initializing the open target project is a separate confirmed action.

## Workspace Usage

1. Install the VSIX and open the IgniteForge activity bar.
2. Follow Getting Started if IgniteForge is not installed.
3. Open a target repo and choose `Set Up Current Project`.
4. Run `IgniteForge: Show Status` from the command palette.
5. Use the IgniteForge activity bar view to browse `docs/ai-sdlc/`.
6. Run init or sync commands from the command palette when status shows missing or outdated files.

## Troubleshooting

If VS Code cannot find `igniteforge`, the user's shell `PATH` may not be visible to VS Code. Set the extension command manually:

```json
{
  "igniteforge.command": "/absolute/path/to/igniteforge/.venv/bin/python",
  "igniteforge.commandArgs": ["/absolute/path/to/igniteforge/setup_ai_tooling.py"]
}
```

If status fails in the extension but works in a normal terminal:

- Restart VS Code after running `./setup.sh`.
- Confirm the target repo is opened as the workspace root.
- Run `IgniteForge: Open Terminal` and test the command from that terminal.
- Confirm the installed IgniteForge version supports `status --json`.

If a user has an older version of IgniteForge without JSON status support, update the IgniteForge checkout and rerun:

```bash
./setup.sh
```

Report reproducible problems through
[GitHub Issues](https://github.com/ignitesol/igniteforge/issues). Do not include
credentials, private source code, customer data, or other sensitive information
in a public issue.
