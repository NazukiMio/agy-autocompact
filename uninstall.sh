#!/usr/bin/env bash
set -euo pipefail

PLUGIN_NAME="autocompact"
TARGET_BASE=""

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

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target)
      [[ $# -ge 2 ]] || { echo "Error: --target requires a directory path" >&2; exit 1; }
      TARGET_BASE="$2"
      shift 2
      ;;
    -h|--help)
      echo "Usage: ./uninstall.sh [--target <dir>]"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

if [[ -z "${TARGET_BASE}" ]]; then
  TARGET_BASE="$(detect_default_target)"
fi

TARGET_DIR="${TARGET_BASE}/${PLUGIN_NAME}"
if [[ -L "${TARGET_DIR}" || -e "${TARGET_DIR}" ]]; then
  rm -rf "${TARGET_DIR}"
  echo "Removed ${TARGET_DIR}"
else
  echo "Not installed at ${TARGET_DIR}"
fi
