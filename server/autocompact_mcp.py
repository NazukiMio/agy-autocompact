#!/usr/bin/env python3
"""Zero-dependency stdio MCP server for Autocompact Settings UI and state."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

PLUGIN_ROOT = Path(__file__).resolve().parent.parent

APP_URI = "ui://autocompact/settings.html"
APP_MIME = "text/html;profile=mcp-app"
PROTOCOL_VERSION = "2024-11-05"


def _ensure_root_on_path() -> None:
    if str(PLUGIN_ROOT) not in sys.path:
        sys.path.insert(0, str(PLUGIN_ROOT))


def _state_payload() -> dict[str, Any]:
    _ensure_root_on_path()
    from lib.store import (
        get_data_dir,
        load_detected_conversations,
        load_detected_models,
        load_settings,
    )

    data_dir = get_data_dir()
    return {
        "settings": load_settings(data_dir),
        "detectedModels": load_detected_models(data_dir),
        "detectedConversations": load_detected_conversations(data_dir),
    }


def _tools_list() -> list[dict[str, Any]]:
    return [
        {
            "name": "open_autocompact_settings",
            "title": "Autocompact Settings",
            "description": (
                "Open the Autocompact Settings panel to view detected Antigravity models "
                "and configure global, per-model, or per-dialog token limits."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
            "_meta": {
                "ui": {"resourceUri": APP_URI},
                "com.google.antigravity/ui": {
                    "entrypoints": [
                        {"type": "aux_pane", "title": "Autocompact Settings"},
                        {"type": "global", "title": "Autocompact Settings"},
                    ]
                },
            },
        },
        {
            "name": "set_dialog_autocompact_limit",
            "title": "Set Dialog Autocompact Limit",
            "description": (
                "Remember or clear a specific autocompact token limit for a "
                "specific dialog/conversation ID. Overrides model and global limits."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "conversationId": {"type": "string"},
                    "limitTokens": {"type": "integer", "minimum": 1},
                    "label": {"type": "string"},
                    "clear": {"type": "boolean"},
                },
                "required": ["conversationId"],
            },
        },
        {
            "name": "get_autocompact_state",
            "title": "Get Autocompact State",
            "description": "Read current autocompact settings, detected models, and dialogs.",
            "inputSchema": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
            "_meta": {"ui": {"visibility": ["app"]}},
        },
        {
            "name": "save_autocompact_settings",
            "title": "Save Autocompact Settings",
            "description": "Persist global, per-model, and per-dialog autocompact settings.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "settings": {"type": "object"},
                },
                "required": ["settings"],
            },
            "_meta": {"ui": {"visibility": ["app"]}},
        },
    ]


def _resources_list() -> list[dict[str, Any]]:
    return [
        {
            "uri": APP_URI,
            "name": "Autocompact Settings",
            "description": "Interactive settings panel for Autocompact token limits.",
            "mimeType": APP_MIME,
        }
    ]


def _read_settings_html() -> str:
    html_path = PLUGIN_ROOT / "ui" / "settings.html"
    return html_path.read_text(encoding="utf-8")


def _handle_tool_call(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "open_autocompact_settings":
        state = _state_payload()
        s = state["settings"]
        summary = (
            f"Autocompact Settings opened (enabled={s['enabled']}, mode={s['mode']}, "
            f"global={s['globalLimitTokens']:,} tokens, "
            f"detectedModels={len(state['detectedModels'])})."
        )
        return {
            "content": [{"type": "text", "text": summary}],
            "structuredContent": state,
        }

    if name == "get_autocompact_state":
        state = _state_payload()
        return {
            "content": [{"type": "text", "text": json.dumps(state)}],
            "structuredContent": state,
        }

    if name == "set_dialog_autocompact_limit":
        _ensure_root_on_path()
        from lib.store import get_data_dir, set_conversation_limit

        data_dir = get_data_dir()
        raw_tokens = arguments.get("limitTokens")
        limit_tokens = int(raw_tokens) if raw_tokens is not None else None
        raw_label = arguments.get("label")
        label = str(raw_label) if raw_label is not None else None
        set_conversation_limit(
            conv_id=str(arguments.get("conversationId") or ""),
            limit_tokens=limit_tokens,
            label=label,
            clear=bool(arguments.get("clear", False)),
            data_dir=data_dir,
        )
        state = _state_payload()
        cid = str(arguments.get("conversationId") or "").strip()
        override = state["settings"].get("conversationLimits", {}).get(cid)
        msg = (
            f"Cleared dialog autocompact limit for {cid}."
            if not override
            else f"Remembered dialog autocompact limit for {cid}: {override}."
        )
        return {
            "content": [{"type": "text", "text": msg}],
            "structuredContent": state,
        }

    if name == "save_autocompact_settings":
        _ensure_root_on_path()
        from lib.store import get_data_dir, save_settings

        data_dir = get_data_dir()
        raw_settings = arguments.get("settings") if isinstance(arguments, dict) else {}
        save_settings(raw_settings if isinstance(raw_settings, dict) else {}, data_dir)
        state = _state_payload()
        return {
            "content": [{"type": "text", "text": "Saved autocompact settings."}],
            "structuredContent": state,
        }

    raise KeyError(f"Unknown tool: {name}")


def _handle_request(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = str(req.get("method") or "")
    raw_params = req.get("params")
    params: dict[str, Any] = raw_params if isinstance(raw_params, dict) else {}

    if method == "notifications/initialized" or req_id is None:
        return None

    try:
        if method == "initialize":
            result: Any = {
                "protocolVersion": params.get("protocolVersion") or PROTOCOL_VERSION,
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                },
                "serverInfo": {"name": "autocompact", "version": "0.1.0"},
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": _tools_list()}
        elif method == "tools/call":
            raw_args = params.get("arguments")
            args: dict[str, Any] = raw_args if isinstance(raw_args, dict) else {}
            result = _handle_tool_call(str(params.get("name") or ""), args)
        elif method == "resources/list":
            result = {"resources": _resources_list()}
        elif method == "resources/read":
            uri = str(params.get("uri") or "")
            if uri != APP_URI:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": f"Unknown resource: {uri}"},
                }
            result = {
                "contents": [
                    {
                        "uri": APP_URI,
                        "mimeType": APP_MIME,
                        "text": _read_settings_html(),
                        "_meta": {"ui": {"prefersBorder": False}},
                    }
                ]
            }
        else:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }

        return {"jsonrpc": "2.0", "id": req_id, "result": result}
    except (ValueError, KeyError, TypeError, OSError) as exc:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32603, "message": str(exc)},
        }


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(req, dict):
            continue
        resp = _handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
