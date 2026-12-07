"""Read Antigravity's recorded context totals and token categories locally."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from collections.abc import Iterable
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from typing import TypedDict

_MAX_SAMPLE_BYTES = 2 * 1024 * 1024
_RECENT_ROWS = 32
_CATEGORY_IDS = {
    "system prompt": "system",
    "chat messages": "messages",
    "tools": "tools",
    "mcp tools": "mcpTools",
    "skills": "skills",
    "plugins": "plugins",
    "subagents": "subagents",
}
_ITEM_CATEGORIES = {"tools", "mcpTools", "skills"}
Fields = dict[int, list[int | bytes]]


class TokenItem(TypedDict):
    name: str
    tokens: int


class TokenGroup(TypedDict):
    id: str
    tokens: int
    items: list[TokenItem]


class ContextWindow(TypedDict):
    used: int
    budget: int | None
    groups: list[TokenGroup]
    breakdownTokens: int | None
    breakdownCurrent: bool


def _varint(data: bytes, position: int) -> tuple[int, int]:
    value = 0
    for shift in range(0, 70, 7):
        byte = data[position]
        position += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, position
    raise ValueError("Invalid protobuf number")


def _fields(data: bytes) -> Fields:
    result: Fields = defaultdict(list)
    position = 0
    while position < len(data):
        tag, position = _varint(data, position)
        field, wire = divmod(tag, 8)
        if not field:
            raise ValueError("Invalid protobuf field")
        if wire == 0:
            value, position = _varint(data, position)
            result[field].append(value)
            continue
        if wire == 2:
            length, position = _varint(data, position)
        elif wire in (1, 5):
            length = 8 if wire == 1 else 4
        else:
            raise ValueError("Unsupported protobuf field type")
        end = position + length
        if end > len(data):
            raise ValueError("Truncated protobuf field")
        if wire == 2:
            result[field].append(data[position:end])
        position = end
    return result


def _number(fields: Fields, number: int) -> int | None:
    values = fields.get(number)
    return values[0] if values and isinstance(values[0], int) else None


def _message(fields: Fields, number: int) -> Fields:
    values = fields.get(number)
    return _fields(values[0]) if values and isinstance(values[0], bytes) else {}


def _label(fields: Fields) -> str:
    values = fields.get(1)
    if not values or not isinstance(values[0], bytes):
        return ""
    return " ".join(values[0].decode("utf-8").split())[:160]


def _groups(breakdown: Fields, total: int) -> list[TokenGroup]:
    if _number(breakdown, 2) != total:
        return []
    tokens: dict[str, int] = defaultdict(int)
    items_by_group: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for value in breakdown.get(1, []):
        if not isinstance(value, bytes):
            continue
        group = _fields(value)
        count = _number(group, 4)
        if not count:
            continue
        kind = _CATEGORY_IDS.get(_label(group).casefold(), "other")
        tokens[kind] += count
        if kind in _ITEM_CATEGORIES:
            for entry in group.get(5, []):
                if not isinstance(entry, bytes):
                    continue
                item = _fields(entry)
                name, item_tokens = _label(item), _number(item, 3)
                if name and item_tokens:
                    items_by_group[kind][name] += item_tokens

    categorized = sum(tokens.values())
    if not categorized or categorized > total:
        return []
    if categorized < total:
        tokens["other"] += total - categorized

    groups: list[TokenGroup] = []
    for kind, count in sorted(tokens.items(), key=lambda entry: (-entry[1], entry[0])):
        items = items_by_group.get(kind, {})
        children: list[TokenItem] = []
        if sum(items.values()) <= count:
            children = [
                {"name": name, "tokens": amount}
                for name, amount in sorted(items.items(), key=lambda item: (-item[1], item[0]))
            ]
        groups.append({"id": kind, "tokens": count, "items": children})
    return groups


def _stamp(path: Path) -> tuple[int, int, int] | None:
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    return stat.st_ino, stat.st_mtime_ns, stat.st_size


def read_context_window(path: Path) -> ContextWindow | None:
    try:
        database = _stamp(path)
        wal = _stamp(path.with_name(path.name + "-wal"))
        if database is None or (
            wal is not None and not path.with_name(path.name + "-shm").is_file()
        ):
            return None
        return _read_context_window(path, database, wal)
    except (OSError, sqlite3.Error):
        return None


@lru_cache(maxsize=32)
def _read_context_window(
    path: Path, database: tuple[int, int, int], wal: tuple[int, int, int] | None
) -> ContextWindow | None:
    mode = "mode=ro" if wal is not None else "mode=ro&immutable=1"
    with closing(sqlite3.connect(f"{path.as_uri()}?{mode}", uri=True, timeout=0.1)) as db:
        rows = db.execute(
            "SELECT CASE WHEN length(data) <= ? THEN data END "
            "FROM gen_metadata ORDER BY idx DESC LIMIT ?",
            (_MAX_SAMPLE_BYTES, _RECENT_ROWS),
        )
        return _scan_samples(raw for (raw,) in rows)


def _scan_samples(samples: Iterable[bytes | None]) -> ContextWindow | None:
    latest: ContextWindow | None = None
    latest_checkpoint: int | None = None
    for raw in samples:
        if not isinstance(raw, bytes):
            continue
        try:
            # gen_metadata.data stores chat model metadata at 1.9 and the window at 1.9.10.
            start = _message(_message(_fields(raw), 1), 9)
            window = _message(start, 10)
            used, budget = _number(window, 1), _number(window, 4) or None
            if used is None:
                continue
            checkpoint = _number(start, 2)
        except (ValueError, IndexError):
            continue

        current = latest is None
        if latest is None:
            latest = {
                "used": used,
                "budget": budget,
                "groups": [],
                "breakdownTokens": None,
                "breakdownCurrent": False,
            }
            latest_checkpoint = checkpoint
        elif checkpoint != latest_checkpoint or budget != latest["budget"]:
            break

        try:
            groups = _groups(_message(window, 3), used)
        except (ValueError, IndexError):
            continue
        if groups:
            latest["groups"] = groups
            latest["breakdownTokens"] = used
            latest["breakdownCurrent"] = current
            return latest
    return latest
