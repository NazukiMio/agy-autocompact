"""Read context samples from the tail of an Antigravity transcript."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import BinaryIO, Iterator

from lib.store import token_count

_BLOCK_SIZE = 64 * 1024
_CHECKPOINT_TYPES = ("CHECKPOINT", "CORTEX_STEP_TYPE_CHECKPOINT")
_PLANNER_TYPES = ("PLANNER_RESPONSE", "CORTEX_STEP_TYPE_PLANNER_RESPONSE")
_HISTORY_TYPES = _CHECKPOINT_TYPES + _PLANNER_TYPES


@dataclass(frozen=True)
class Usage:
    tokens: int | None = None
    model: str = ""
    compacted: bool = False
    has_history: bool = False
    step: int | None = None


def _reverse_lines(file: BinaryIO) -> Iterator[bytes]:
    position = file.seek(0, 2)
    fragments: list[bytes] = []
    while position:
        length = min(position, _BLOCK_SIZE)
        position -= length
        file.seek(position)
        block = file.read(length)
        lines = block.split(b"\n")
        if len(lines) == 1:
            fragments.append(block)
            continue
        yield b"".join([lines[-1], *reversed(fragments)])
        yield from reversed(lines[1:-1])
        fragments = [lines[0]]
    yield b"".join(reversed(fragments))


def read_usage(filename: str) -> Usage:
    if not filename:
        return Usage()
    try:
        stat = Path(filename).stat()
    except OSError:
        return Usage()
    return _read_usage(filename, stat.st_mtime_ns, stat.st_size)


@lru_cache(maxsize=128)
def _read_usage(filename: str, modified_ns: int, size: int) -> Usage:
    try:
        with Path(filename).open("rb") as transcript:
            return _scan_usage(_reverse_lines(transcript))
    except OSError:
        return Usage()


def _scan_usage(lines: Iterator[bytes]) -> Usage:
    user_turns = 0
    has_history = False
    for line in lines:
        try:
            step = json.loads(line)
        except (ValueError, UnicodeError):
            continue
        if not isinstance(step, dict):
            continue
        kind = step.get("type")
        if kind in ("USER_INPUT", "CORTEX_STEP_TYPE_USER_INPUT"):
            user_turns += 1
        has_history = has_history or kind in _HISTORY_TYPES
        status = step.get("status")
        if status not in (None, "DONE", "CORTEX_STEP_STATUS_DONE"):
            continue
        model = step.get("model")
        model = model if isinstance(model, str) else ""
        if kind in _CHECKPOINT_TYPES:
            return Usage(
                model=model,
                compacted=True,
                has_history=True,
                step=token_count(step.get("step_index")),
            )
        if kind is not None and kind not in _PLANNER_TYPES:
            continue
        input_tokens = token_count(step.get("input_tokens"))
        cache_tokens = token_count(step.get("cache_read_tokens"))
        if input_tokens is not None or cache_tokens is not None:
            return Usage(
                (input_tokens or 0) + (cache_tokens or 0),
                model,
                has_history=True,
                step=token_count(step.get("step_index")),
            )
    return Usage(has_history=has_history or user_turns > 1)
