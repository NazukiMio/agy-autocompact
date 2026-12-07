#!/usr/bin/env python3
"""Record local usage without adding messages to normal turns."""

from __future__ import annotations

import json
import re
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
_USER_REQUEST = re.compile(
    r"\s*<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>\s*"
    r"(?:<ADDITIONAL_METADATA>.*?</ADDITIONAL_METADATA>\s*)?",
    re.DOTALL,
)
_COMMAND = re.compile(r"/autocompact(?:[ \t]+([^\n]*))?", re.IGNORECASE)
_TOKENS = re.compile(r"(\d{1,9}(?:\.\d{1,3})?)\s*([km]?)", re.IGNORECASE)
_HELP = "Use /autocompact 200k, /autocompact status, or /autocompact reset."


def _reply(message: str) -> dict[str, Any]:
    return {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": (
                        "The local Autocompact command has already been processed. "
                        "Reply to the user with the result below in one short message. "
                        "Do not call any tools or apply the command again.\n\n"
                        f"{message}"
                    ),
                },
            },
        ],
    }


def handle(payload: dict[str, Any]) -> dict[str, Any]:
    from lib.store import (
        conversation_record,
        get_data_dir,
        load_settings,
        record_conversation,
        resolve_limit,
        set_limit,
        valid_conversation_id,
    )
    from lib.usage import read_usage

    cid = str(payload.get("conversationId") or "")
    if not valid_conversation_id(cid):
        return {}
    root = get_data_dir()
    event = str(payload.get("hookEventName") or "")
    transcript = str(payload.get("transcriptPath") or "")
    usage = read_usage(transcript) if event == "SessionStart" else None
    model = str(payload.get("modelName") or "").strip()
    model = "" if model.lower() in {"auto", "unknown"} else model
    record_conversation(
        root,
        cid,
        event,
        model,
        transcript,
        str(payload.get("cwd") or ""),
        bool(usage and usage.has_history),
    )
    raw = str(payload.get("lastUserInput") or "")
    wrapped = _USER_REQUEST.fullmatch(raw)
    request = (wrapped.group(1) if wrapped else raw).strip()
    if event == "Stop":
        if (
            payload.get("fullyIdle") is True
            and payload.get("terminationReason") == "NO_TOOL_CALL"
            and not payload.get("continuationActive")
            and not re.match(r"/(?:auto)?compact(?:\s|$)", request, re.IGNORECASE)
        ):
            from lib.native_compact import queue_if_due

            queue_if_due(root, cid)
        return {}
    if event != "PreInvocation" or payload.get("invocationNum", 0) not in (0, None):
        return {}
    match = _COMMAND.fullmatch(request)
    if not match:
        return {}

    args = (match.group(1) or "").strip().lower()
    if args in ("status", "info"):
        row = conversation_record(root, cid)
        usage = read_usage(str(row.get("transcript") or ""))
        limit, _ = resolve_limit(
            load_settings(root),
            cid,
            usage.model or str(row.get("model") or ""),
            row.get("enrollment"),
        )
        used = (
            "Waiting for a usage sample"
            if usage.tokens is None
            else f"{usage.tokens:,} tokens used"
        )
        limit_text = f"plugin threshold {limit:,}" if limit else "monitor only"
        return _reply(f"Autocompact · {used} · {limit_text}")
    if args in ("reset", "clear"):
        set_limit(root, "conversation", cid, None)
        return _reply("Conversation override cleared. Check the side panel for the active limit.")
    scope = "conversation"
    parts = args.split(None, 1)
    if parts and parts[0] == "global":
        scope = "global"
        args = parts[1].strip() if len(parts) > 1 else ""
        if args in ("reset", "clear"):
            set_limit(root, scope, "", None)
            return _reply("Cleared the default threshold for new conversations.")
    value = _TOKENS.fullmatch(args.replace(",", "").replace("_", ""))
    if not value:
        return _reply(_HELP)
    scale = {"": 1, "k": 1000, "m": 1000000}[value.group(2)]
    requested = Decimal(value.group(1)) * scale
    if not (1 <= requested <= 100_000_000 and requested == int(requested)):
        return _reply("Enter a whole number from 1 to 100,000,000 tokens.")
    set_limit(root, scope, cid, int(requested))
    target = "new conversations" if scope == "global" else "this conversation"
    return _reply(f"Plugin threshold for {target} set to {int(requested):,} tokens.")


def main() -> None:
    sys.path.insert(0, str(PLUGIN_ROOT))
    try:
        payload = json.load(sys.stdin)
        print(json.dumps(handle(payload) if isinstance(payload, dict) else {}))
    except (ValueError, OSError):
        print("{}")


if __name__ == "__main__":
    main()
