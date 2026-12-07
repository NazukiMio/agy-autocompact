"""Local settings and per-conversation telemetry shared by hooks and the panel."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from uuid import uuid4

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

_ID = re.compile(r"[a-zA-Z0-9_-]{1,128}\Z")
VALID_LANGUAGES = frozenset({"auto", "en", "zh", "es"})


def get_data_dir() -> Path:
    plugin_data = os.environ.get("PLUGIN_DATA")
    app_data = os.environ.get("ANTIGRAVITY_APP_DATA_DIR")
    if plugin_data:
        path = Path(plugin_data).expanduser()
    elif app_data and Path(app_data).is_absolute():
        profile_data = Path(app_data)
        path = profile_data / "plugin_data" / "autocompact"
        legacy = profile_data.parent / "config" / "plugin-data" / "autocompact"
        if not path.exists() and legacy.is_dir():
            path = legacy
    else:
        path = Path("~/.gemini/config/plugin-data/autocompact").expanduser()
    path.mkdir(parents=True, exist_ok=True)
    return path


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def _replace_file(source: str, target: Path) -> None:
    if sys.platform != "win32":
        os.replace(source, target)
        return
    for attempt in range(5):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.02)


@contextmanager
def file_lock(path: Path, *, blocking: bool = True) -> Iterator[bool]:
    """Hold an exclusive advisory file lock across POSIX and Windows."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as lock:
        if sys.platform == "win32":
            lock.seek(0, os.SEEK_END)
            if lock.tell() == 0:
                lock.write(b"\0")
                lock.flush()
            acquired = False
            try:
                while True:
                    lock.seek(0)
                    try:
                        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                    except OSError:
                        if not blocking:
                            yield False
                            return
                        time.sleep(0.02)
                    else:
                        acquired = True
                        break
                yield True
            finally:
                if acquired:
                    lock.seek(0)
                    msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            flags = fcntl.LOCK_EX if blocking else fcntl.LOCK_EX | fcntl.LOCK_NB
            try:
                fcntl.flock(lock.fileno(), flags)
            except BlockingIOError:
                yield False
                return
            try:
                yield True
            finally:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, filename = tempfile.mkstemp(dir=path.parent, prefix=".tmp_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump(value, out, ensure_ascii=False)
        _replace_file(filename, path)
    finally:
        Path(filename).unlink(missing_ok=True)


def token_count(value: object) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 16:
        return int(value)
    return None


def _limit_map(value: object) -> dict[str, int]:
    if not isinstance(value, dict):
        return {}
    limits = {}
    for key, entry in value.items():
        limit = token_count(entry.get("limitTokens") if isinstance(entry, dict) else entry)
        if isinstance(key, str) and key and limit:
            limits[key] = limit
    return limits


def load_settings(root: Path) -> dict[str, Any]:
    raw = read_json(root / "settings.json")
    limit = token_count(raw.get("globalLimitTokens")) or None
    enrollment = raw.get("globalEnrollment")
    if "globalEnrollment" not in raw and limit != 200_000 and raw.get("enabled", True):
        enrollment = "legacy" if limit else None
    if not isinstance(enrollment, str) or not enrollment:
        limit = enrollment = None
    labels = raw.get("conversationLabels", {})
    labels = labels if isinstance(labels, dict) else {}
    legacy = raw.get("conversationLimits")
    if isinstance(legacy, dict):
        for cid, entry in legacy.items():
            if isinstance(entry, dict) and isinstance(entry.get("label"), str):
                labels.setdefault(cid, entry["label"])
    raw_lang = raw.get("language")
    language = raw_lang if isinstance(raw_lang, str) and raw_lang in VALID_LANGUAGES else "auto"
    return {
        "automatic": raw.get("automatic") is True,
        "language": language,
        "globalLimitTokens": limit,
        "globalEnrollment": enrollment,
        "modelLimits": _limit_map(raw.get("modelLimits")),
        "conversationLimits": _limit_map(raw.get("conversationLimits")),
        "conversationLabels": labels,
    }


def set_language(root: Path, language: str) -> None:
    """Persist the panel display language preference."""
    if language not in VALID_LANGUAGES:
        raise ValueError("Choose auto, en, zh, or es.")
    with file_lock(root / "settings.lock"):
        settings = load_settings(root)
        settings["language"] = language
        write_json(root / "settings.json", settings)


def set_automatic(root: Path, enabled: bool) -> None:
    with file_lock(root / "settings.lock"):
        settings = load_settings(root)
        settings["automatic"] = enabled
        write_json(root / "settings.json", settings)


def set_limit(root: Path, scope: str, key: str, value: int | None) -> None:
    if scope not in {"global", "model", "conversation"}:
        raise ValueError("Unknown threshold scope.")
    if scope == "conversation" and not valid_conversation_id(key):
        raise ValueError("Select a conversation first.")
    if scope == "model" and (not key.strip() or len(key) > 160):
        raise ValueError("Enter a model ID of up to 160 characters.")
    if value is not None and (token_count(value) != value or not 0 < value <= 100_000_000):
        raise ValueError("Enter a whole number from 1 to 100,000,000 tokens.")
    with file_lock(root / "settings.lock"):
        settings = load_settings(root)
        if scope == "global":
            previous = settings["globalEnrollment"]
            settings["globalLimitTokens"] = value
            settings["globalEnrollment"] = (previous or uuid4().hex) if value else None
        else:
            limits = settings["modelLimits" if scope == "model" else "conversationLimits"]
            if value is None:
                limits.pop(key, None)
            else:
                limits[key] = value
        write_json(root / "settings.json", settings)


def resolve_limit(
    settings: dict[str, Any], conversation_id: str, model: str, enrollment: object
) -> tuple[int | None, str | None]:
    override = settings["conversationLimits"].get(conversation_id)
    if override:
        return int(override), "conversation"
    if not enrollment or enrollment != settings["globalEnrollment"]:
        return None, None
    override = settings["modelLimits"].get(model)
    if override:
        return int(override), "model"
    return settings["globalLimitTokens"], "global"


def valid_conversation_id(value: str) -> bool:
    return bool(_ID.fullmatch(value))


def conversation_record(root: Path, conversation_id: str) -> dict[str, Any]:
    if not valid_conversation_id(conversation_id):
        return {}
    return read_json(root / "telemetry" / f"{conversation_id}.json")


def record_conversation(
    root: Path,
    conversation_id: str,
    event: str,
    model: str,
    transcript: str,
    cwd: str,
    has_history: bool,
) -> None:
    if not valid_conversation_id(conversation_id):
        return
    path = root / "telemetry" / f"{conversation_id}.json"
    previous = read_json(path)
    enrollment = previous.get("enrollment")
    if event == "SessionStart" and not previous and not has_history:
        if conversation_id not in read_json(root / "detected_conversations.json"):
            enrollment = load_settings(root)["globalEnrollment"]
    write_json(
        path,
        {
            "model": model or previous.get("model", ""),
            "workspace": Path(cwd).name if cwd else previous.get("workspace", ""),
            "transcript": transcript or previous.get("transcript", ""),
            "enrollment": enrollment,
            "updatedAt": int(time.time()),
        },
    )


def known_conversations(root: Path) -> dict[str, dict[str, Any]]:
    legacy = read_json(root / "detected_conversations.json")
    conversations = {
        cid: {
            "model": row.get("lastModel", ""),
            "workspace": row.get("workspace", ""),
            "updatedAt": row.get("lastSeen", 0),
        }
        for cid, row in legacy.items()
        if valid_conversation_id(cid) and isinstance(row, dict)
    }
    for item in (root / "telemetry").glob("*.json"):
        if not valid_conversation_id(item.stem):
            continue
        row = read_json(item)
        if not row:
            continue
        conversations[item.stem] = {
            "model": row.get("model", ""),
            "workspace": row.get("workspace", ""),
            "updatedAt": row.get("updatedAt", 0),
        }
    return conversations
