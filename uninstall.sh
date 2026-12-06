#!/usr/bin/env bash
set -euo pipefail

PLUGIN_NAME="autocompact"
TARGET_BASE="${ANTIGRAVITY_PLUGINS_DIR:-${HOME}/.gemini/config/plugins}"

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

TARGET_DIR="${TARGET_BASE}/${PLUGIN_NAME}"
if [[ -L "${TARGET_DIR}" || -e "${TARGET_DIR}" ]]; then
  rm -rf "${TARGET_DIR}"
  echo "Removed ${TARGET_DIR}"
else
  echo "Not installed at ${TARGET_DIR}"
fi
