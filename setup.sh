#!/usr/bin/env bash
# Bootstrap the IgniteForge virtual environment and install dependencies.

# Give people a clear command when the script was started with another shell.
if [ -z "${BASH_VERSION:-}" ]; then
    echo "Error: setup.sh requires Bash. Run it with: bash setup.sh" >&2
    exit 1
fi

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${SCRIPT_DIR}/.venv"
USER_BIN_DIR="${HOME}/.local/bin"
LAUNCHER_PATH="${USER_BIN_DIR}/igniteforge"
# Keep the old command working for existing scripts and editor settings.
LEGACY_LAUNCHER_PATH="${USER_BIN_DIR}/ignite-dev-kit"
SYSTEM_FILE_VALIDATOR="${SCRIPT_DIR}/tools/validate_system_files.py"

# Check the tools used by setup before creating or changing local files.
if ! command -v git >/dev/null 2>&1; then
    echo "Error: Git is required but was not found on PATH." >&2
    echo "Install Git, then rerun: bash setup.sh" >&2
    exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "Error: Python 3.11 or newer is required but Python 3 was not found on PATH." >&2
    echo "Install Python 3.11 or newer with venv support, then rerun: bash setup.sh" >&2
    exit 1
fi

if ! python3 -c 'import sys; raise SystemExit(sys.version_info < (3, 11))' >/dev/null 2>&1; then
    echo "Error: Python 3.11 or newer is required." >&2
    echo "Upgrade Python, then rerun: bash setup.sh" >&2
    exit 1
fi

if ! python3 -c 'import venv' >/dev/null 2>&1; then
    echo "Error: this Python 3 installation does not include the venv module." >&2
    echo "Install your system's Python venv package (often python3-venv), then rerun: bash setup.sh" >&2
    exit 1
fi

# Stop early with a useful message when a checkout is missing a required runtime file.
if [ ! -f "${SYSTEM_FILE_VALIDATOR}" ]; then
    echo "Error: IgniteForge checkout is incomplete; missing ${SYSTEM_FILE_VALIDATOR}." >&2
    echo "Update or reinstall the checkout before running setup.sh." >&2
    exit 1
fi

if [ ! -d "${VENV_DIR}" ]; then
    echo "Creating virtual environment at ${VENV_DIR} ..."
    if ! python3 -m venv "${VENV_DIR}"; then
        echo "Error: Python could not create the virtual environment." >&2
        echo "Install your system's Python venv package (often python3-venv), remove the incomplete .venv directory, and rerun: bash setup.sh" >&2
        exit 1
    fi
fi

echo "Installing dependencies ..."
if ! "${VENV_DIR}/bin/pip" install --quiet --upgrade pip; then
    echo "Error: pip could not update itself. Check internet access, proxy settings, and PyPI availability, then rerun: bash setup.sh" >&2
    exit 1
fi
if ! "${VENV_DIR}/bin/pip" install --quiet --upgrade -r "${SCRIPT_DIR}/requirements.txt"; then
    echo "Error: project dependencies could not be installed. Check internet access, proxy settings, and PyPI availability, then rerun: bash setup.sh" >&2
    exit 1
fi
"${VENV_DIR}/bin/pip" uninstall --quiet --yes textual >/dev/null 2>&1 || true

echo "Installing igniteforge launcher ..."
mkdir -p "${USER_BIN_DIR}"
# Quote the checkout path as shell data before embedding it in the launcher.
printf -v SCRIPT_DIR_QUOTED '%q' "${SCRIPT_DIR}"
cat > "${LAUNCHER_PATH}" <<EOF
#!/usr/bin/env bash
set -euo pipefail

DEV_KIT_DIR=${SCRIPT_DIR_QUOTED}
PYTHON_BIN="\${DEV_KIT_DIR}/.venv/bin/python"
CLI="\${DEV_KIT_DIR}/setup_ai_tooling.py"
# Report why the dashboard cannot claim a current release status until the remote check completes.
DEV_KIT_UPGRADE_STATUS="Check unavailable"

check_for_dev_kit_upgrade() {
    # Only ask in a real terminal so scripts never get stuck waiting for input.
    if [ ! -t 0 ] || [ ! -t 1 ]; then
        return 0
    fi

    # Skip quietly when this utility is not running from a normal git checkout.
    if ! git -C "\${DEV_KIT_DIR}" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
        return 0
    fi

    local branch
    branch="\$(git -C "\${DEV_KIT_DIR}" symbolic-ref --quiet --short HEAD 2>/dev/null)" || return 0

    # A branch without an upstream has no remote branch to compare against.
    if ! git -C "\${DEV_KIT_DIR}" rev-parse --abbrev-ref --symbolic-full-name '@{u}' >/dev/null 2>&1; then
        return 0
    fi

    # Show activity while the network check runs so opening the dashboard never looks frozen.
    local fetch_pid spinner_frame=0
    local spinner='|/-\\'
    printf 'Checking for igniteforge updates... |'
    git -C "\${DEV_KIT_DIR}" fetch --quiet >/dev/null 2>&1 &
    fetch_pid="\$!"
    while kill -0 "\${fetch_pid}" 2>/dev/null; do
        sleep 0.1
        spinner_frame="\$((spinner_frame + 1))"
        printf '\\b%s' "\${spinner:spinner_frame % 4:1}"
    done
    if ! wait "\${fetch_pid}"; then
        printf '\\b unable to check; continuing with the current version.\\n'
        DEV_KIT_UPGRADE_STATUS="Check unavailable"
        return 0
    fi
    printf '\\b done.\\n'

    local behind_count
    behind_count="\$(git -C "\${DEV_KIT_DIR}" rev-list --count 'HEAD..@{u}' 2>/dev/null)" || return 0
    if [ "\${behind_count}" = "0" ]; then
        DEV_KIT_UPGRADE_STATUS="Latest"
        return 0
    fi
    DEV_KIT_UPGRADE_STATUS="Upgrade available (\${behind_count} update(s))"

    local answer
    printf 'igniteforge has %s update(s) available on branch %s. Upgrade now? [y/N] ' "\${behind_count}" "\${branch}"
    if ! read -r answer; then
        return 0
    fi
    case "\${answer}" in
        [Yy]|[Yy][Ee][Ss])
            # Pull only fast-forward updates so local work is never merged unexpectedly.
            if git -C "\${DEV_KIT_DIR}" pull --ff-only; then
                DEV_KIT_UPGRADE_STATUS="Latest"
            else
                printf 'igniteforge upgrade failed; continuing with the current version.\\n'
            fi
            ;;
        *)
            printf 'Skipping igniteforge upgrade.\\n'
            ;;
    esac
}

check_for_dev_kit_upgrade

# Let the interactive dashboard describe the result of this launcher's remote check.
export IGNITE_DEV_KIT_UPGRADE_STATUS="\${DEV_KIT_UPGRADE_STATUS}"

if [ "\$#" -eq 0 ]; then
    exec "\${PYTHON_BIN}" "\${CLI}" projects tui
fi

exec "\${PYTHON_BIN}" "\${CLI}" "\$@"
EOF
chmod +x "${LAUNCHER_PATH}"

# Forward the previous command name to the same launcher, including every argument.
printf -v LAUNCHER_PATH_QUOTED '%q' "${LAUNCHER_PATH}"
cat > "${LEGACY_LAUNCHER_PATH}" <<EOF
#!/usr/bin/env bash
# Existing scripts can keep using the old name while new users run igniteforge.
exec ${LAUNCHER_PATH_QUOTED} "\$@"
EOF
chmod +x "${LEGACY_LAUNCHER_PATH}"

echo ""
echo "Setup complete. Run the tool with:"
echo "  ${VENV_DIR}/bin/python ${SCRIPT_DIR}/setup_ai_tooling.py <command> [options]"
echo "  igniteforge"

case ":${PATH}:" in
    *":${USER_BIN_DIR}:"*) ;;
    *)
        echo ""
        echo "Note: ${USER_BIN_DIR} is not on PATH yet."
        echo "Add this to your shell profile, then restart your terminal:"
        echo "  export PATH=\"\$HOME/.local/bin:\$PATH\""
        ;;
esac
