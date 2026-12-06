"""Shared settings, detected-model/dialog registries, and per-conversation state."""

from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any

DEFAULT_SETTINGS: dict[str, Any] = {
    "enabled": True,
    "mode": "auto_handoff",
    "globalLimitTokens": 200000,
    "cooldownMinutes": 10,
    "modelLimits": {},
    "conversationLimits": {},
}


def get_data_dir() -> Path:
    """Return the persistent plugin data directory."""
    raw = os.environ.get("PLUGIN_DATA") or os.path.expanduser(
        "~/.gemini/config/plugin-data/autocompact"
    )
    path = Path(raw)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return default


def _write_json_atomic(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp_", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, sort_keys=True)
            fh.write("\n")
        os.replace(tmp_name, path)
    except OSError:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def _positive_int(value: Any, fallback: int) -> int:
    try:
        parsed = int(value)
        return parsed if parsed > 0 else fallback
    except (TypeError, ValueError):
        return fallback


def _non_negative_int(value: Any, fallback: int) -> int:
    try:
        parsed = int(value)
        return parsed if parsed >= 0 else fallback
    except (TypeError, ValueError):
        return fallback


def _sanitize_limit_map(raw_map: Any, allow_label: bool = False) -> dict[str, dict[str, Any]]:
    clean: dict[str, dict[str, Any]] = {}
    if not isinstance(raw_map, dict):
        return clean
    for key, limits in raw_map.items():
        name = str(key).strip()
        if not name or not isinstance(limits, dict):
            continue
        entry: dict[str, Any] = {}
        if limits.get("limitTokens") not in (None, ""):
            entry["limitTokens"] = _positive_int(
                limits["limitTokens"], int(DEFAULT_SETTINGS["globalLimitTokens"])
            )
        if allow_label and limits.get("label"):
            entry["label"] = str(limits["label"]).strip()[:80]
        if entry:
            clean[name] = entry
    return clean


def sanitize_settings(raw: Any) -> dict[str, Any]:
    """Validate and normalize settings against defaults."""
    data = raw if isinstance(raw, dict) else {}
    raw_mode = data.get("mode")
    mode = raw_mode if raw_mode in ("auto_handoff", "notify_only") else "auto_handoff"

    return {
        "enabled": bool(data.get("enabled", DEFAULT_SETTINGS["enabled"])),
        "mode": mode,
        "globalLimitTokens": _positive_int(
            data.get("globalLimitTokens"), int(DEFAULT_SETTINGS["globalLimitTokens"])
        ),
        "cooldownMinutes": _non_negative_int(
            data.get("cooldownMinutes"), int(DEFAULT_SETTINGS["cooldownMinutes"])
        ),
        "modelLimits": _sanitize_limit_map(data.get("modelLimits"), allow_label=False),
        "conversationLimits": _sanitize_limit_map(
            data.get("conversationLimits"), allow_label=True
        ),
    }


def load_settings(data_dir: Path | None = None) -> dict[str, Any]:
    """Load settings from disk, creating defaults on first run."""
    root = data_dir or get_data_dir()
    path = root / "settings.json"
    if not path.exists():
        settings = sanitize_settings(DEFAULT_SETTINGS)
        _write_json_atomic(path, settings)
        return settings
    return sanitize_settings(_read_json(path, DEFAULT_SETTINGS))


def save_settings(raw_settings: dict[str, Any], data_dir: Path | None = None) -> dict[str, Any]:
    """Sanitize and persist settings to disk."""
    root = data_dir or get_data_dir()
    settings = sanitize_settings(raw_settings)
    _write_json_atomic(root / "settings.json", settings)
    return settings


def set_conversation_limit(
    conv_id: str,
    limit_tokens: int | None = None,
    label: str | None = None,
    clear: bool = False,
    data_dir: Path | None = None,
) -> dict[str, Any]:
    """Set or clear a per-dialog token limit and return updated settings."""
    root = data_dir or get_data_dir()
    settings = load_settings(root)
    cid = (conv_id or "").strip()
    if not cid:
        raise ValueError("conversationId is required")

    conv_limits = dict(settings.get("conversationLimits") or {})
    if clear:
        conv_limits.pop(cid, None)
    else:
        entry = dict(conv_limits.get(cid) or {})
        if limit_tokens is not None:
            entry["limitTokens"] = limit_tokens
        if label is not None and label.strip():
            entry["label"] = label.strip()
        if "limitTokens" not in entry:
            raise ValueError("Provide limitTokens or clear=true")
        conv_limits[cid] = entry

    settings["conversationLimits"] = conv_limits
    return save_settings(settings, root)


def load_detected_models(data_dir: Path | None = None) -> dict[str, Any]:
    """Return map of model names detected from Antigravity hook payloads."""
    root = data_dir or get_data_dir()
    raw = _read_json(root / "detected_models.json", {})
    return raw if isinstance(raw, dict) else {}


def record_detected_model(
    model_name: str,
    last_tokens: int = 0,
    data_dir: Path | None = None,
) -> None:
    """Record or update metadata for a model seen in a hook payload."""
    name = (model_name or "").strip()
    if not name:
        return
    root = data_dir or get_data_dir()
    path = root / "detected_models.json"
    models = load_detected_models(root)
    now = int(time.time())
    raw_existing = models.get(name)
    existing: dict[str, Any] = raw_existing if isinstance(raw_existing, dict) else {}
    models[name] = {
        "firstSeen": existing.get("firstSeen", now),
        "lastSeen": now,
        "lastTokens": last_tokens,
    }
    _write_json_atomic(path, models)


def load_detected_conversations(data_dir: Path | None = None) -> dict[str, Any]:
    """Return map of conversations detected from Antigravity hook payloads."""
    root = data_dir or get_data_dir()
    raw = _read_json(root / "detected_conversations.json", {})
    return raw if isinstance(raw, dict) else {}


def record_detected_conversation(
    conv_id: str,
    model_name: str = "",
    last_tokens: int = 0,
    cwd: str = "",
    data_dir: Path | None = None,
) -> None:
    """Record or update metadata for a conversation seen in a hook payload."""
    cid = (conv_id or "").strip()
    if not cid:
        return
    root = data_dir or get_data_dir()
    path = root / "detected_conversations.json"
    convs = load_detected_conversations(root)
    now = int(time.time())
    raw_existing = convs.get(cid)
    existing: dict[str, Any] = raw_existing if isinstance(raw_existing, dict) else {}
    convs[cid] = {
        "firstSeen": existing.get("firstSeen", now),
        "lastSeen": now,
        "lastModel": model_name or existing.get("lastModel", ""),
        "lastTokens": last_tokens,
        "workspace": Path(cwd).name if cwd else existing.get("workspace", ""),
    }
    _write_json_atomic(path, convs)


def resolve_limit(
    settings: dict[str, Any], model_name: str, conv_id: str = ""
) -> tuple[int, str]:
    """Resolve (limit_tokens, source) with dialog > model > global precedence."""
    global_tokens = int(settings.get("globalLimitTokens", DEFAULT_SETTINGS["globalLimitTokens"]))

    conv_limits = settings.get("conversationLimits", {})
    conv_override = conv_limits.get(conv_id) if isinstance(conv_limits, dict) and conv_id else None
    if isinstance(conv_override, dict) and "limitTokens" in conv_override:
        return int(conv_override["limitTokens"]), f"dialog:{conv_id}"

    model_limits = settings.get("modelLimits", {})
    model_override = model_limits.get(model_name) if isinstance(model_limits, dict) else None
    if isinstance(model_override, dict) and "limitTokens" in model_override:
        return int(model_override["limitTokens"]), f"model:{model_name}"

    return global_tokens, "global"


def _safe_conv_id(conv_id: str) -> str:
    return "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in (conv_id or "default"))


def load_conv_state(conv_id: str, data_dir: Path | None = None) -> dict[str, Any]:
    """Load per-conversation trigger state."""
    root = data_dir or get_data_dir()
    path = root / "state" / f"{_safe_conv_id(conv_id)}.json"
    raw = _read_json(path, {})
    return raw if isinstance(raw, dict) else {}


def save_conv_state(conv_id: str, state: dict[str, Any], data_dir: Path | None = None) -> None:
    """Persist per-conversation trigger state."""
    root = data_dir or get_data_dir()
    path = root / "state" / f"{_safe_conv_id(conv_id)}.json"
    _write_json_atomic(path, state)
