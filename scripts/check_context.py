#!/usr/bin/env python3
"""PreInvocation hook: reads Antigravity transcript token usage and triggers autocompact."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent


def read_transcript_usage(transcript_path: str) -> tuple[int, str]:
    """Return (latest_total_tokens, detected_model) from Antigravity's transcript.jsonl."""
    if not transcript_path:
        return 0, ""
    path = Path(transcript_path)
    if not path.is_file():
        return 0, ""

    latest_tokens = 0
    latest_model = ""
    try:
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            for raw_line in fh:
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(entry, dict):
                    continue
                if entry.get("model"):
                    latest_model = str(entry["model"]).strip()
                if any(
                    k in entry for k in ("input_tokens", "cache_read_tokens", "output_tokens")
                ):
                    latest_tokens = (
                        int(entry.get("input_tokens") or 0)
                        + int(entry.get("cache_read_tokens") or 0)
                        + int(entry.get("output_tokens") or 0)
                    )
    except (OSError, ValueError, TypeError):
        return 0, ""

    return latest_tokens, latest_model


def main() -> None:
    if str(PLUGIN_ROOT) not in sys.path:
        sys.path.insert(0, str(PLUGIN_ROOT))
    from lib.store import (
        get_data_dir,
        load_conv_state,
        load_settings,
        record_detected_conversation,
        record_detected_model,
        resolve_limit,
        save_conv_state,
    )

    try:
        payload = json.load(sys.stdin)
    except (OSError, json.JSONDecodeError, ValueError):
        print("{}")
        return

    if not isinstance(payload, dict):
        print("{}")
        return

    data_dir = get_data_dir()
    settings = load_settings(data_dir)
    raw_model = str(payload.get("modelName") or "").strip()
    transcript_path = str(payload.get("transcriptPath") or "")
    conv_id = str(payload.get("conversationId") or "default")
    cwd = str(payload.get("cwd") or "")

    total_tokens, transcript_model = read_transcript_usage(transcript_path)
    model_name = (
        transcript_model
        if transcript_model and raw_model in ("", "auto", "unknown")
        else (raw_model or transcript_model or "unknown")
    )

    record_detected_model(model_name, total_tokens, data_dir)
    record_detected_conversation(conv_id, model_name, total_tokens, cwd, data_dir)

    if not settings.get("enabled", True):
        print("{}")
        return

    limit_tokens, limit_source = resolve_limit(settings, model_name, conv_id)
    if total_tokens < limit_tokens:
        print("{}")
        return

    cooldown_sec = int(settings.get("cooldownMinutes", 10)) * 60
    conv_state = load_conv_state(conv_id, data_dir)
    now = int(time.time())
    last_triggered = int(conv_state.get("lastTriggeredAt", 0))
    if last_triggered and (now - last_triggered) < cooldown_sec:
        print("{}")
        return

    save_conv_state(
        conv_id,
        {
            "lastTriggeredAt": now,
            "triggerCount": int(conv_state.get("triggerCount", 0)) + 1,
            "lastModel": model_name,
            "lastTokens": total_tokens,
        },
        data_dir,
    )

    mode = settings.get("mode", "auto_handoff")
    action = (
        "create a fresh continuation conversation"
        if mode == "auto_handoff"
        else "recommend /compact to the user"
    )
    notice = (
        f"[AUTOCOMPACT_TRIGGERED] Context reached {total_tokens:,} tokens "
        f"(limit {limit_tokens:,} tokens via {limit_source}, model={model_name}, "
        f"mode={mode}). Follow the `autocompact` skill now: produce the structured handoff "
        f"summary and {action}."
    )

    print(
        json.dumps(
            {
                "injectSteps": [
                    {
                        "systemMessage": {
                            "systemMessage": notice,
                        }
                    }
                ]
            }
        )
    )


if __name__ == "__main__":
    main()
