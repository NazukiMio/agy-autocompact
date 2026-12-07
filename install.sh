#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN_NAME="autocompact"
TARGET_BASE=""
MODE="copy"

detect_default_target() {
  if [[ -n "${ANTIGRAVITY_PLUGINS_DIR:-}" ]]; then
    printf '%s\n' "${ANTIGRAVITY_PLUGINS_DIR}"
    return
  fi
  if [[ -n "${ANTIGRAVITY_APP_DATA_DIR:-}" ]]; then
    printf '%s\n' "$(dirname "${ANTIGRAVITY_APP_DATA_DIR}")/config/plugins"
    return
  fi
  local profile_match=""
  for candidate in "${HOME}"/.antigravity-profiles/*/home/.gemini/config/plugins; do
    if [[ -d "${candidate}" ]]; then
      profile_match="${candidate}"
      break
    fi
  done
  if [[ -n "${profile_match}" ]]; then
    printf '%s\n' "${profile_match}"
  else
    printf '%s\n' "${HOME}/.gemini/config/plugins"
  fi
}

usage() {
  cat <<EOF
Usage: ./install.sh [options]

Options:
  --symlink           Symlink the repository instead of copying (for development)
  --target <dir>      Install into <dir>/${PLUGIN_NAME}
  -h, --help          Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --symlink)
      MODE="symlink"
      shift
      ;;
    --target)
      [[ $# -ge 2 ]] || { echo "Error: --target requires a directory path" >&2; exit 1; }
      TARGET_BASE="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

if [[ -z "${TARGET_BASE}" ]]; then
  TARGET_BASE="$(detect_default_target)"
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 is required but was not found in PATH." >&2
  exit 1
fi

TARGET_DIR="${TARGET_BASE}/${PLUGIN_NAME}"
mkdir -p "${TARGET_BASE}"

if [[ -L "${TARGET_DIR}" || -e "${TARGET_DIR}" ]]; then
  rm -rf "${TARGET_DIR}"
fi

if [[ "${MODE}" == "symlink" ]]; then
  ln -s "${SCRIPT_DIR}" "${TARGET_DIR}"
  echo "Symlinked ${PLUGIN_NAME} -> ${TARGET_DIR}"
else
  mkdir -p "${TARGET_DIR}"
  for item in plugin.json hooks.json mcp_config.json rules skills scripts server lib ui sidecars; do
    if [[ -e "${SCRIPT_DIR}/${item}" ]]; then
      cp -R "${SCRIPT_DIR}/${item}" "${TARGET_DIR}/${item}"
    fi
  done
  find "${TARGET_DIR}" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true
  chmod +x "${TARGET_DIR}/scripts/check_context.py" "${TARGET_DIR}/server/autocompact_mcp.py"
  echo "Installed ${PLUGIN_NAME} to ${TARGET_DIR}"
fi

cat <<EOF

Done! Antigravity discovers new plugins in ${TARGET_BASE} automatically.
Next steps:
  1. Open "Autocompact Settings" from the side pane (+) menu or left sidebar.
  2. Configure your global default, per-model, or per-dialog token limits.
EOF
