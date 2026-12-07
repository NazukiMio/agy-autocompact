#!/usr/bin/env python3
"""Local MCP App for viewing context usage and editing plugin thresholds."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_URI = "ui://autocompact/settings.html"
APP_MIME = "text/html;profile=mcp-app"
SIDECAR_ID = "autocompact/native_compact"


def _configure_sidecar(enabled: bool) -> None:
    from lib.store import write_json

    plugin = Path(__file__).absolute().parents[1]
    if plugin.name != "autocompact" or plugin.parent.name != "plugins":
        data_dir = Path(os.environ.get("PLUGIN_DATA", ""))
        if not data_dir.is_absolute() or data_dir.parts[-3:] != (
            "antigravity",
            "plugin_data",
            "autocompact",
        ):
            raise ValueError("Open this panel from the installed Antigravity plugin.")
        plugin = data_dir.parents[2] / "config" / "plugins" / "autocompact"
        if not plugin.is_dir():
            raise ValueError("Open this panel from the installed Antigravity plugin.")
    config_path = plugin.parent.parent / "config.json"
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        config = {}
    if not isinstance(config, dict):
        raise ValueError("Antigravity configuration is not a JSON object.")
    sidecars = config.setdefault("sidecars", {})
    if not isinstance(sidecars, dict):
        raise ValueError("Antigravity Sidecar configuration is invalid.")
    entry = sidecars.setdefault(SIDECAR_ID, {})
    if not isinstance(entry, dict):
        raise ValueError("Autocompact Sidecar configuration is invalid.")
    if entry.get("enabled") is not enabled:
        entry["enabled"] = enabled
        write_json(config_path, config)


def _panel_state(arguments: dict[str, Any], active_id: str) -> dict[str, Any]:
    from lib.conversation_names import app_data_dir, conversation_names
    from lib.store import (
        conversation_record,
        get_data_dir,
        known_conversations,
        load_settings,
        read_json,
        resolve_limit,
        valid_conversation_id,
    )
    from lib.usage import read_usage

    root = get_data_dir()
    settings = load_settings(root)
    cid = arguments.get("conversationId", active_id)
    if not isinstance(cid, str) or not valid_conversation_id(cid):
        cid = ""
    row = conversation_record(root, cid)
    transcript = str(row.get("transcript") or "")
    app_data = app_data_dir(root)
    if cid and app_data is not None:
        logs = app_data / "brain" / cid / ".system_generated" / "logs"
        for filename in ("transcript_full.jsonl", "transcript.jsonl"):
            path = logs / filename
            if path.is_file():
                transcript = str(path)
                break
    usage = read_usage(transcript)
    model = usage.model or str(row.get("model") or "")
    limit, source = resolve_limit(settings, cid, model, row.get("enrollment"))
    state: dict[str, Any] = {
        "automatic": settings["automatic"],
        "language": settings["language"],
        "conversationId": cid,
        "globalLimitTokens": settings["globalLimitTokens"],
        "modelLimits": settings["modelLimits"],
        "conversation": {
            "model": model,
            "tokens": usage.tokens,
            "compacted": usage.compacted,
            "threshold": limit,
            "source": source,
            "override": settings["conversationLimits"].get(cid),
        },
    }
    heartbeat = read_json(root / "compact-worker.json").get("activeAt")
    state["workerReady"] = isinstance(heartbeat, (int, float)) and 0 <= time.time() - heartbeat < 15
    if settings["automatic"] and valid_conversation_id(cid):
        attempt = read_json(root / "compact-attempts" / f"{cid}.json")
        if usage.step is not None and attempt.get("step") == usage.step:
            status = attempt.get("status")
            requested_at = attempt.get("requestedAt")
            if status in {"submitting", "accepted"} and (
                not isinstance(requested_at, (int, float)) or time.time() - requested_at > 90
            ):
                status = "unconfirmed"
            state["conversation"]["automaticStatus"] = status
    include = arguments.get("includeConversations", True)
    conversations = known_conversations(root) if include else {}
    ids = set(conversations)
    if cid:
        ids.add(cid)
    names = conversation_names(root, ids)
    for key in ids:
        entry = conversations.get(key, row if key == cid else {})
        name = names.get(key, {})
        legacy = settings["conversationLabels"].get(key)
        fields = {
            "title": name.get("title") or (legacy.strip() if isinstance(legacy, str) else ""),
            "project": name.get("project", entry.get("workspace", "")),
        }
        if key == cid:
            state["conversation"].update(fields)
        if key in conversations:
            conversations[key].update(fields)
    if include:
        state["conversations"] = conversations
    return state


def _tools() -> list[dict[str, Any]]:
    selection = {
        "conversationId": {"type": "string"},
        "includeConversations": {"type": "boolean"},
    }
    app_only = {"ui": {"visibility": ["app"]}}
    return [
        {
            "name": "open_autocompact_settings",
            "title": "Autocompact Settings",
            "description": "Open the local context meter and threshold settings.",
            "inputSchema": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
            "_meta": {
                "ui": {"resourceUri": SETTINGS_URI},
                "com.google.antigravity/ui": {
                    "entrypoints": [
                        {"type": "aux_pane", "title": "Autocompact"},
                        {"type": "global", "title": "Autocompact Settings"},
                    ]
                },
            },
        },
        {
            "name": "get_autocompact_state",
            "description": "Read context usage and thresholds for the panel.",
            "inputSchema": {"type": "object", "properties": selection},
            "_meta": app_only,
        },
        {
            "name": "set_autocompact_limit",
            "description": "Update or clear one plugin threshold.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    **selection,
                    "followActive": {"type": "boolean"},
                    "scope": {"type": "string", "enum": ["global", "model", "conversation"]},
                    "key": {"type": "string"},
                    "tokens": {"type": ["integer", "null"]},
                },
                "required": ["scope", "tokens"],
            },
            "_meta": app_only,
        },
        {
            "name": "set_autocompact_automatic",
            "description": "Enable or disable the authorized native worker from the panel.",
            "inputSchema": {
                "type": "object",
                "properties": {**selection, "enabled": {"type": "boolean"}},
                "required": ["enabled"],
            },
            "_meta": app_only,
        },
        {
            "name": "set_autocompact_language",
            "description": "Update the panel display language.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    **selection,
                    "language": {"type": "string", "enum": ["auto", "en", "zh", "es"]},
                },
                "required": ["language"],
            },
            "_meta": app_only,
        },
        {
            "name": "copy_compact_command",
            "description": "Copy the native /compact command to the local clipboard.",
            "inputSchema": {"type": "object", "properties": {}},
            "_meta": app_only,
        },
    ]


def _call_tool(name: str, arguments: dict[str, Any], active_id: str) -> dict[str, Any]:
    from lib.store import get_data_dir, set_automatic, set_language, set_limit

    if name == "open_autocompact_settings":
        return {"content": [{"type": "text", "text": "Opened Autocompact Settings."}]}
    if name == "copy_compact_command":
        clipboard = shutil.which("pbcopy") or shutil.which("wl-copy") or shutil.which("xclip")
        if clipboard is None:
            raise ValueError("Clipboard unavailable. Type /compact in the Antigravity composer.")
        command = [clipboard]
        if Path(clipboard).name == "xclip":
            command.extend(["-selection", "clipboard"])
        subprocess.run(command, input="/compact", text=True, check=True, timeout=3)
        return {"content": [{"type": "text", "text": "Copied /compact."}]}
    if name == "set_autocompact_automatic":
        enabled = arguments.get("enabled")
        if not isinstance(enabled, bool):
            raise ValueError("Choose whether to enable automatic compaction.")
        root = get_data_dir()
        if not enabled:
            set_automatic(root, False)
        _configure_sidecar(enabled)
        if enabled:
            set_automatic(root, True)
    elif name == "set_autocompact_language":
        language = arguments.get("language")
        if not isinstance(language, str):
            raise ValueError("Choose auto, en, zh, or es.")
        set_language(get_data_dir(), language)
    elif name == "set_autocompact_limit":
        if "tokens" not in arguments:
            raise ValueError("Provide a threshold or clear it.")
        scope, key = str(arguments.get("scope") or ""), str(arguments.get("key") or "")
        if scope == "conversation" and arguments.get("followActive") is True and key != active_id:
            raise ValueError("The active conversation changed. Reloading its threshold.")
        set_limit(get_data_dir(), scope, key, arguments["tokens"])
    elif name != "get_autocompact_state":
        raise ValueError("Unknown Autocompact tool.")
    return {
        "content": [{"type": "text", "text": "Autocompact panel data."}],
        "structuredContent": _panel_state(arguments, active_id),
    }


def _resource() -> dict[str, str]:
    return {"uri": SETTINGS_URI, "name": "Autocompact Settings", "mimeType": APP_MIME}


def _handle_request(request: dict[str, Any]) -> dict[str, Any] | None:
    req_id = request.get("id")
    if req_id is None:
        return None
    method = request.get("method")
    response = {"jsonrpc": "2.0", "id": req_id}
    params = request.get("params", {})
    if not isinstance(params, dict):
        return {**response, "error": {"code": -32602, "message": "Expected an object for params."}}
    try:
        result: dict[str, Any]
        if method == "initialize":
            result = {
                "protocolVersion": params.get("protocolVersion") or "2024-11-05",
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                },
                "serverInfo": {"name": "autocompact", "version": "0.2.0"},
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": _tools()}
        elif method == "tools/call":
            from lib.store import valid_conversation_id

            arguments = params.get("arguments", {})
            if not isinstance(arguments, dict):
                raise ValueError("Expected an object for tool arguments.")
            metadata = params.get("_meta")
            active = (
                metadata.get("antigravity.google/conversation_id")
                if isinstance(metadata, dict)
                else None
            )
            active_id = active if isinstance(active, str) and valid_conversation_id(active) else ""
            result = _call_tool(params.get("name", ""), arguments, active_id)
        elif method == "resources/list":
            result = {"resources": [_resource()]}
        elif method == "resources/read" and params.get("uri") == SETTINGS_URI:
            result = {
                "contents": [
                    {
                        "uri": SETTINGS_URI,
                        "mimeType": APP_MIME,
                        "text": (ROOT / "ui" / "settings.html").read_text(encoding="utf-8"),
                        "_meta": {"ui": {"prefersBorder": False}},
                    }
                ]
            }
        else:
            return {
                **response,
                "error": {"code": -32601, "message": "Method or resource unavailable."},
            }
        return {**response, "result": result}
    except (ValueError, TypeError, OSError, subprocess.SubprocessError) as exc:
        return {**response, "error": {"code": -32603, "message": str(exc)}}


def main() -> None:
    sys.path.insert(0, str(ROOT))
    for line in sys.stdin:
        try:
            request = json.loads(line)
        except ValueError:
            continue
        if isinstance(request, dict):
            response = _handle_request(request)
            if response is not None:
                print(json.dumps(response), flush=True)


if __name__ == "__main__":
    main()
