"""Cross-platform installer and uninstaller for the Autocompact Antigravity plugin."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

PLUGIN_NAME = "autocompact"
PLUGIN_ITEMS = (
    "plugin.json",
    "hooks.json",
    "mcp_config.json",
    "skills",
    "scripts",
    "server",
    "lib",
    "ui",
    "sidecars",
)
REPO_ROOT = Path(__file__).resolve().parent.parent


def detect_default_target(
    home: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> Path:
    """Resolve the default Antigravity plugins directory for the current user."""
    environ = os.environ if env is None else env
    if plugins_dir := environ.get("ANTIGRAVITY_PLUGINS_DIR"):
        return Path(plugins_dir).expanduser()
    if app_data := environ.get("ANTIGRAVITY_APP_DATA_DIR"):
        return Path(app_data).expanduser().parent / "config" / "plugins"
    user_home = Path.home() if home is None else home
    profiles = user_home / ".antigravity-profiles"
    if profiles.is_dir():
        for candidate in sorted(profiles.glob("*/home/.gemini/config/plugins")):
            if candidate.is_dir():
                return candidate
    return user_home / ".gemini" / "config" / "plugins"


def _remove_path(path: Path) -> None:
    if path.is_symlink():
        if sys.platform == "win32" and path.is_dir():
            path.rmdir()
        else:
            path.unlink()
    elif path.is_file():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)


def _ignore_caches(_directory: str, names: list[str]) -> set[str]:
    return {name for name in names if name == "__pycache__" or name.endswith(".pyc")}


def _read_json_obj(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else None


def _write_json_obj(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _adapt_windows_manifests(target_dir: Path, python_executable: str) -> None:
    """Rewrite copied plugin manifests on Windows to invoke the detected Python binary."""
    mcp_path = target_dir / "mcp_config.json"
    if (mcp := _read_json_obj(mcp_path)) is not None:
        servers = mcp.get("mcpServers")
        if isinstance(servers, dict):
            entry = servers.get(PLUGIN_NAME)
            if isinstance(entry, dict) and entry.get("command") == "python3":
                entry["command"] = python_executable
                _write_json_obj(mcp_path, mcp)

    sidecar_path = target_dir / "sidecars" / "native_compact" / "sidecar.json"
    if (sidecar := _read_json_obj(sidecar_path)) is not None:
        if sidecar.get("command") == "python3":
            sidecar["command"] = python_executable
            _write_json_obj(sidecar_path, sidecar)

    hooks_path = target_dir / "hooks.json"
    if (hooks := _read_json_obj(hooks_path)) is not None:
        quoted = f'"{python_executable}" '
        changed = False
        for group in hooks.values():
            if not isinstance(group, dict):
                continue
            for entries in group.values():
                if not isinstance(entries, list):
                    continue
                for hook in entries:
                    if not isinstance(hook, dict):
                        continue
                    command = hook.get("command")
                    if isinstance(command, str) and command.startswith("python3 "):
                        hook["command"] = quoted + command[len("python3 ") :]
                        changed = True
        if changed:
            _write_json_obj(hooks_path, hooks)


def install(
    source_root: Path,
    target_base: Path,
    *,
    symlink: bool = False,
    adapt_windows: bool | None = None,
    python_executable: str = sys.executable,
) -> Path:
    """Install the plugin bundle into ``target_base / autocompact``."""
    target_base.mkdir(parents=True, exist_ok=True)
    target_dir = target_base / PLUGIN_NAME
    if target_dir.is_symlink() or target_dir.exists():
        _remove_path(target_dir)

    if symlink:
        target_dir.symlink_to(source_root, target_is_directory=True)
        return target_dir

    target_dir.mkdir(parents=True, exist_ok=True)
    for item in PLUGIN_ITEMS:
        src = source_root / item
        dst = target_dir / item
        if src.is_dir():
            shutil.copytree(src, dst, ignore=_ignore_caches)
        elif src.is_file():
            shutil.copy2(src, dst)

    use_windows = (sys.platform == "win32") if adapt_windows is None else adapt_windows
    if use_windows:
        _adapt_windows_manifests(target_dir, python_executable)
    else:
        for rel in ("scripts/check_context.py", "server/autocompact_mcp.py"):
            exe = target_dir / rel
            if exe.is_file():
                exe.chmod(exe.stat().st_mode | 0o111)

    return target_dir


def uninstall(target_base: Path) -> Path | None:
    """Remove the installed plugin directory or symlink if present."""
    target_dir = target_base / PLUGIN_NAME
    if target_dir.is_symlink() or target_dir.exists():
        _remove_path(target_dir)
        return target_dir
    return None


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for installing or uninstalling the plugin."""
    if sys.version_info < (3, 10):
        print("Error: Python 3.10 or later is required.", file=sys.stderr)
        return 1

    parser = argparse.ArgumentParser(description="Install or uninstall agy-autocompact.")
    parser.add_argument(
        "--symlink",
        action="store_true",
        help="Symlink the repository instead of copying (for development)",
    )
    parser.add_argument(
        "--target",
        type=Path,
        default=None,
        help=f"Install or uninstall inside <dir>/{PLUGIN_NAME}",
    )
    parser.add_argument(
        "--uninstall",
        action="store_true",
        help="Remove the installed plugin instead of installing",
    )
    args = parser.parse_args(argv)
    target_base = args.target.expanduser() if args.target else detect_default_target()

    if args.uninstall:
        removed = uninstall(target_base)
        if removed:
            print(f"Removed {removed}")
        else:
            print(f"Not installed at {target_base / PLUGIN_NAME}")
        return 0

    try:
        target_dir = install(REPO_ROOT, target_base, symlink=args.symlink)
    except OSError as exc:
        print(f"Error: failed to install plugin: {exc}", file=sys.stderr)
        return 1

    verb = "Symlinked" if args.symlink else "Installed"
    print(f"{verb} {PLUGIN_NAME} -> {target_dir}")
    print(f"\nDone! Antigravity discovers new plugins in {target_base} automatically.")
    print("Next steps:")
    print('  1. Open "Autocompact" from the conversation side pane (+) or (⋮) menu.')
    print("  2. Configure your global default, per-model, or per-dialog token limits.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
