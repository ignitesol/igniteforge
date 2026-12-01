#!/usr/bin/env bash
# Build a disposable VS Code environment for testing the complete first-run journey.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TEST_ROOT="${IGNITEFORGE_E2E_ROOT:-/tmp/igniteforge-onboarding-e2e}"
TEST_HOME="${TEST_ROOT}/home"
USER_DATA_DIR="${TEST_ROOT}/user-data"
EXTENSIONS_DIR="${TEST_ROOT}/extensions"
TARGET_PROJECT="${TEST_ROOT}/target-project"
MARKER_FILE="${TEST_ROOT}/.igniteforge-onboarding-e2e"
MARKER_CONTENT="igniteforge-onboarding-e2e:${TEST_ROOT}"
BOOTSTRAP_REPOSITORY="${IGNITEFORGE_E2E_REPOSITORY:-https://github.com/ignitesol/igniteforge.git}"
BOOTSTRAP_BRANCH="${IGNITEFORGE_E2E_BRANCH:-main}"

usage() {
    cat <<'EOF'
Usage: ./vscode-extension/test-onboarding-flow.sh <command> [options]

Commands:
  setup              Create the isolated profile, test project, and extension install.
  launch             Open the test project in the isolated VS Code instance.
  status             Show which isolated test components have been created.
  teardown [--yes]   Remove the isolated environment after a safety check.
  help                Show this help.

Optional environment variables:
  IGNITEFORGE_E2E_ROOT        Test directory (default: /tmp/igniteforge-onboarding-e2e)
  IGNITEFORGE_E2E_CODE        VS Code command (default: code, then code-insiders)
  IGNITEFORGE_E2E_VSIX        Exact VSIX to install (default: newest local VSIX)
  IGNITEFORGE_E2E_REPOSITORY  Repository cloned by onboarding
  IGNITEFORGE_E2E_BRANCH      Branch cloned by onboarding (default: main)
EOF
}

fail() {
    printf 'Error: %s\n' "$*" >&2
    exit 1
}

find_code_command() {
    # Respect an explicit command so developers can test another VS Code edition.
    if [ -n "${IGNITEFORGE_E2E_CODE:-}" ]; then
        command -v "${IGNITEFORGE_E2E_CODE}" >/dev/null 2>&1 \
            || fail "VS Code command not found: ${IGNITEFORGE_E2E_CODE}"
        printf '%s\n' "${IGNITEFORGE_E2E_CODE}"
        return
    fi

    if command -v code >/dev/null 2>&1; then
        printf '%s\n' "code"
    elif command -v code-insiders >/dev/null 2>&1; then
        printf '%s\n' "code-insiders"
    else
        fail "Neither code nor code-insiders is available on PATH."
    fi
}

find_latest_vsix() {
    # Pick by modification time so an older filename cannot win accidentally.
    if [ -n "${IGNITEFORGE_E2E_VSIX:-}" ]; then
        [ -f "${IGNITEFORGE_E2E_VSIX}" ] \
            || fail "VSIX not found: ${IGNITEFORGE_E2E_VSIX}"
        printf '%s\n' "${IGNITEFORGE_E2E_VSIX}"
        return
    fi

    local latest=""
    local candidate
    for candidate in "${SCRIPT_DIR}"/*.vsix; do
        [ -f "${candidate}" ] || continue
        if [ -z "${latest}" ] || [ "${candidate}" -nt "${latest}" ]; then
            latest="${candidate}"
        fi
    done
    [ -n "${latest}" ] || fail "No packaged VSIX was found in ${SCRIPT_DIR}."
    printf '%s\n' "${latest}"
}

json_escape() {
    # Escape the few characters that can change a JSON string in generated settings.
    local value="$1"
    value="${value//\\/\\\\}"
    value="${value//\"/\\\"}"
    value="${value//$'\n'/\\n}"
    printf '%s' "${value}"
}

is_test_environment() {
    # The marker prevents teardown from deleting an unrelated directory by mistake.
    [ -f "${MARKER_FILE}" ] \
        && [ "$(<"${MARKER_FILE}")" = "${MARKER_CONTENT}" ]
}

validate_test_root() {
    # Keep destructive teardown limited to a clearly named disposable directory.
    case "${TEST_ROOT}" in
        /tmp/igniteforge-*) ;;
        *) fail "IGNITEFORGE_E2E_ROOT must be an absolute path below /tmp named igniteforge-*." ;;
    esac
    case "/${TEST_ROOT}/" in
        */../*|*/./*) fail "IGNITEFORGE_E2E_ROOT must not contain relative path segments." ;;
    esac
}

setup_environment() {
    local code_command
    local vsix
    local escaped_repository
    local escaped_branch

    command -v git >/dev/null 2>&1 || fail "Git is required."
    code_command="$(find_code_command)"
    vsix="$(find_latest_vsix)"

    if [ -e "${TEST_ROOT}" ]; then
        fail "${TEST_ROOT} already exists. Run teardown first or choose another IGNITEFORGE_E2E_ROOT."
    fi

    mkdir -p "${TEST_HOME}" "${USER_DATA_DIR}/User" "${EXTENSIONS_DIR}" "${TARGET_PROJECT}"
    printf '%s\n' "${MARKER_CONTENT}" > "${MARKER_FILE}"

    escaped_repository="$(json_escape "${BOOTSTRAP_REPOSITORY}")"
    escaped_branch="$(json_escape "${BOOTSTRAP_BRANCH}")"
    # The fake command makes first-run detection ignore any real launcher already on PATH.
    cat > "${USER_DATA_DIR}/User/settings.json" <<EOF
{
  "igniteforge.command": "igniteforge-e2e-not-installed",
  "igniteforge.commandArgs": [],
  "igniteforge.bootstrapRepository": "${escaped_repository}",
  "igniteforge.bootstrapBranch": "${escaped_branch}"
}
EOF

    git -C "${TARGET_PROJECT}" init -b main >/dev/null

    # HOME keeps setup.sh's launcher inside the test area instead of replacing the real one.
    HOME="${TEST_HOME}" "${code_command}" \
        --user-data-dir "${USER_DATA_DIR}" \
        --extensions-dir "${EXTENSIONS_DIR}" \
        --install-extension "${vsix}" \
        --force

    printf '\nIsolated onboarding environment created.\n'
    printf '  Test root:      %s\n' "${TEST_ROOT}"
    printf '  Target project: %s\n' "${TARGET_PROJECT}"
    printf '  VSIX:           %s\n' "${vsix}"
    printf '  Repository:     %s\n' "${BOOTSTRAP_REPOSITORY}"
    printf '  Branch:         %s\n' "${BOOTSTRAP_BRANCH}"
    printf '\nNext: %s launch\n' "$0"

}

launch_environment() {
    local code_command
    is_test_environment || fail "No test environment found at ${TEST_ROOT}. Run setup first."
    code_command="$(find_code_command)"

    # Reuse the same isolated directories so restart detection can also be tested.
    HOME="${TEST_HOME}" "${code_command}" \
        --user-data-dir "${USER_DATA_DIR}" \
        --extensions-dir "${EXTENSIONS_DIR}" \
        --new-window \
        "${TARGET_PROJECT}"
}

show_status() {
    printf 'Test root:      %s\n' "${TEST_ROOT}"
    printf 'Safety marker:  %s\n' "$([ -f "${MARKER_FILE}" ] && printf present || printf missing)"
    printf 'VS Code data:   %s\n' "$([ -d "${USER_DATA_DIR}" ] && printf present || printf missing)"
    printf 'Extensions:     %s\n' "$([ -d "${EXTENSIONS_DIR}" ] && printf present || printf missing)"
    printf 'Target project: %s\n' "$([ -d "${TARGET_PROJECT}/.git" ] && printf present || printf missing)"
    printf 'Test launcher:  %s\n' "$([ -f "${TEST_HOME}/.local/bin/igniteforge" ] && printf present || printf not-created-yet)"
}

teardown_environment() {
    local assume_yes="${1:-}"
    is_test_environment || fail "Refusing to remove ${TEST_ROOT}: the E2E safety marker is missing or invalid."

    if [ "${assume_yes}" != "--yes" ]; then
        printf 'Close the isolated VS Code window before continuing.\n'
        printf 'Remove the complete test environment at %s? [y/N] ' "${TEST_ROOT}"
        read -r answer
        case "${answer}" in
            [Yy]|[Yy][Ee][Ss]) ;;
            *) printf 'Teardown cancelled.\n'; return ;;
        esac
    fi

    rm -rf -- "${TEST_ROOT}"
    printf 'Removed isolated onboarding environment: %s\n' "${TEST_ROOT}"
}

validate_test_root

case "${1:-help}" in
    setup)
        setup_environment
        ;;
    launch)
        launch_environment
        ;;
    status)
        show_status
        ;;
    teardown)
        teardown_environment "${2:-}"
        ;;
    help|-h|--help)
        usage
        ;;
    *)
        usage >&2
        exit 2
        ;;
esac
