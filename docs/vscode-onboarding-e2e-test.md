# VS Code Onboarding End-to-End Test

This guide tests the complete first-run journey without changing the normal VS
Code profile, existing IgniteForge checkout, launcher, or real projects.

The helper creates a disposable environment under
`/tmp/igniteforge-onboarding-e2e`. Setup and teardown are separate commands so
the generated files and extension state remain available for inspection during
the test.

## What is isolated

The helper gives the test its own:

- VS Code user-data directory and saved extension state.
- VS Code extension directory.
- Home directory, including the launcher written by `setup.sh`.
- Empty Git repository that acts as the target project.

The helper uses the public HTTPS repository by default and does not copy SSH
configuration, keys, or credentials into the disposable home.

## Prerequisites

Run these commands from the root of `igniteforge`:

```bash
command -v git
command -v code || command -v code-insiders
```

At least one packaged `.vsix` must exist in `vscode-extension/`. The helper
selects the most recently modified package. To choose a specific package, set
`IGNITEFORGE_E2E_VSIX` to its absolute path.

## 1. Create the isolated test environment

```bash
./vscode-extension/test-onboarding-flow.sh setup
```

Setup performs only local preparation:

1. Creates the disposable home, VS Code profile, extension directory, and target project.
2. Creates a safety marker used by teardown.
3. Configures a deliberately missing CLI command so the existing real installation cannot skip onboarding.
4. Initializes the disposable target as a Git repository without committing anything.
5. Installs the latest local VSIX into the isolated extension directory.

Setup does not clone the IgniteForge repository. Cloning and running repository code still require confirmation inside the extension.

## 2. Launch the isolated VS Code instance

```bash
./vscode-extension/test-onboarding-flow.sh launch
```

Trust the disposable workspace when VS Code asks. Getting Started should open automatically and show:

- Installation status: **Not installed**.
- Git, Python 3.11 or newer with `venv`, and Bash prerequisite results.
- Repository `https://github.com/ignitesol/igniteforge.git`.
- Branch `main`.
- A managed checkout below the isolated VS Code user-data directory.

## 3. Test installation

1. Select **Install IgniteForge**.
2. Review the repository, branch, destination, and setup effects in the modal.
3. Select **Clone and Run Setup**.
4. Follow progress in the **IgniteForge** output channel.
5. Confirm that Getting Started changes to **Ready**.

If cloning fails, use **Retry in Terminal** to see Git's complete network or
credential error, then use **Recheck** or **Repair Installation**.

The launcher created during this test is written below the disposable home:

```text
/tmp/igniteforge-onboarding-e2e/home/.local/bin/igniteforge
```

It does not replace the normal `~/.local/bin/igniteforge`.

## 4. Test current-project initialization

1. Select **Set Up Current Project**.
2. Review and accept the separate project confirmation.
3. Complete any project or skill choices presented by IgniteForge.
4. Open **Current Project** and confirm that AI dev-file readiness is shown.
5. Open **Project Dashboard** and confirm that the disposable project was registered automatically and appears.
6. Open **Cheatsheet** and confirm that selected skills are reflected.

Inspect the target from another terminal if needed:

```bash
git -C /tmp/igniteforge-onboarding-e2e/target-project status --short
rg --files /tmp/igniteforge-onboarding-e2e/target-project/.ai-dev
rg --files /tmp/igniteforge-onboarding-e2e/target-project/docs/ai-sdlc
rg -n '\.github/skills/|\.codex/skills/|\.claude/skills/|\.ai-dev/ai-sdlc\.local\.json' \
  /tmp/igniteforge-onboarding-e2e/target-project/.gitignore
```

No test commit is required.

## 5. Test restart detection

Close the isolated VS Code window, then launch it again:

```bash
./vscode-extension/test-onboarding-flow.sh launch
```

The extension should reconnect to the installed checkout and project actions should remain available. It should not return to the uninstalled state.

## 6. Test repair and dirty-checkout protection

To simulate a disconnected command, change these settings inside the isolated VS Code instance:

```json
{
  "igniteforge.command": "igniteforge-e2e-not-installed",
  "igniteforge.commandArgs": []
}
```

Then open **Getting Started** and select **Recheck**. The page should report **Needs repair** because the managed checkout exists but the configured command is unavailable.

Select **Repair Installation**. A successful repair should:

1. Require confirmation.
2. Run `git pull --ff-only` for `main`.
3. Rerun `setup.sh` with visible logs.
4. Reconnect the extension to the checkout.

To test protection against overwriting local work, add an untracked file to the managed checkout, disconnect the command again, and attempt repair. Repair should stop because the checkout is dirty. Remove only that disposable test file before retrying.

## 7. Check or remove the environment

Show which test components exist:

```bash
./vscode-extension/test-onboarding-flow.sh status
```

Close the isolated VS Code window and run the guarded teardown:

```bash
./vscode-extension/test-onboarding-flow.sh teardown
```

For non-interactive cleanup:

```bash
./vscode-extension/test-onboarding-flow.sh teardown --yes
```

Teardown refuses to remove the directory unless the safety marker created by setup is present and valid.

## Optional overrides

Use another test directory or VS Code edition without modifying the script:

```bash
IGNITEFORGE_E2E_ROOT=/tmp/igniteforge-test-2 \
IGNITEFORGE_E2E_CODE=code-insiders \
./vscode-extension/test-onboarding-flow.sh setup
```

Test another repository, branch, or VSIX:

```bash
IGNITEFORGE_E2E_REPOSITORY=https://github.com/ignitesol/igniteforge.git \
IGNITEFORGE_E2E_BRANCH=main \
IGNITEFORGE_E2E_VSIX="$PWD/vscode-extension/ignite-forge-2026.7.12-v142322.vsix" \
./vscode-extension/test-onboarding-flow.sh setup
```

Use the same environment variables for `launch`, `status`, and `teardown` when overriding the test root or VS Code command.
