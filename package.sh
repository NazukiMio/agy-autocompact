#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_DIR="${SCRIPT_DIR}/dist"
STAGE_DIR="$(mktemp -d)"
ARCHIVE_NAME="agy-autocompact.tar.gz"

cleanup() {
  rm -rf "${STAGE_DIR}"
}
trap cleanup EXIT

PKG_DIR="${STAGE_DIR}/agy-autocompact"
mkdir -p "${PKG_DIR}" "${OUT_DIR}"

for item in plugin.json hooks.json mcp_config.json skills scripts server lib ui sidecars install.sh uninstall.sh install.ps1 uninstall.ps1 README.md README.zh-CN.md README.es.md; do
  if [[ -e "${SCRIPT_DIR}/${item}" ]]; then
    cp -R "${SCRIPT_DIR}/${item}" "${PKG_DIR}/${item}"
  fi
done

find "${PKG_DIR}" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true
chmod +x "${PKG_DIR}/install.sh" "${PKG_DIR}/uninstall.sh" "${PKG_DIR}/scripts/check_context.py" "${PKG_DIR}/server/autocompact_mcp.py"

COPYFILE_DISABLE=1 tar -czf "${OUT_DIR}/${ARCHIVE_NAME}" -C "${STAGE_DIR}" "agy-autocompact"
echo "Created ${OUT_DIR}/${ARCHIVE_NAME}"
