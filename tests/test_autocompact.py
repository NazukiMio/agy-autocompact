"""Smoke and unit tests for Autocompact hook and MCP server."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent


class AutocompactTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.data_dir = self.tmp_path / "plugin_data"
        self.transcript = self.tmp_path / "transcript.jsonl"
        self.env = {**os.environ, "PLUGIN_DATA": str(self.data_dir)}

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run_hook(self, payload: dict[str, Any]) -> dict[str, Any]:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "check_context.py")],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            env=self.env,
            check=True,
        )
        result: dict[str, Any] = json.loads(proc.stdout)
        return result

    def _rpc(self, requests: list[dict[str, Any]]) -> list[dict[str, Any]]:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "server" / "autocompact_mcp.py")],
            input="\n".join(json.dumps(r) for r in requests) + "\n",
            text=True,
            capture_output=True,
            env=self.env,
            check=True,
        )
        return [json.loads(line) for line in proc.stdout.strip().splitlines() if line]

    def _write_transcript(self, entries: list[dict[str, Any]]) -> None:
        self.transcript.write_text(
            "\n".join(json.dumps(item) for item in entries) + "\n",
            encoding="utf-8",
        )

    def test_hook_reads_real_tokens_and_triggers_on_threshold(self) -> None:
        self._write_transcript(
            [
                {"step_index": 0, "type": "USER_INPUT"},
                {
                    "step_index": 1,
                    "type": "PLANNER_RESPONSE",
                    "model": "gemini-4-hydrogen-low",
                    "input_tokens": 12000,
                    "cache_read_tokens": 8000,
                    "output_tokens": 500,
                },
            ]
        )
        payload = {
            "conversationId": "conv-1",
            "transcriptPath": str(self.transcript),
            "modelName": "auto",
        }
        res_under = self._run_hook(payload)
        self.assertEqual(res_under, {})

        detected = json.loads((self.data_dir / "detected_models.json").read_text(encoding="utf-8"))
        self.assertIn("gemini-4-hydrogen-low", detected)
        self.assertEqual(detected["gemini-4-hydrogen-low"]["lastTokens"], 20500)

        # Exceed default 200,000 token threshold
        self._write_transcript(
            [
                {
                    "step_index": 2,
                    "type": "PLANNER_RESPONSE",
                    "model": "gemini-4-hydrogen-low",
                    "input_tokens": 25000,
                    "cache_read_tokens": 180000,
                    "output_tokens": 1200,
                }
            ]
        )
        res_over = self._run_hook(payload)
        self.assertIn("injectSteps", res_over)
        msg = res_over["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("[AUTOCOMPACT_TRIGGERED]", msg)
        self.assertIn("206,200 tokens", msg)
        self.assertIn("gemini-4-hydrogen-low", msg)

        # Cooldown prevents immediate re-trigger (thrashing guard)
        res_cooldown = self._run_hook(payload)
        self.assertEqual(res_cooldown, {})

    def test_per_model_override_via_mcp_and_offline_html(self) -> None:
        resps = self._rpc(
            [
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "resources/read",
                    "params": {"uri": "ui://autocompact/settings.html"},
                },
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {
                        "name": "save_autocompact_settings",
                        "arguments": {
                            "settings": {
                                "enabled": True,
                                "mode": "notify_only",
                                "globalLimitTokens": 200000,
                                "cooldownMinutes": 10,
                                "modelLimits": {"custom-small-model": {"limitTokens": 50000}},
                            }
                        },
                    },
                },
            ]
        )
        self.assertEqual(len(resps), 4)
        tools = [t["name"] for t in resps[1]["result"]["tools"]]
        self.assertIn("open_autocompact_settings", tools)
        html = resps[2]["result"]["contents"][0]["text"]
        self.assertIn("Autocompact Settings", html)
        self.assertNotIn("https://esm.sh", html)

        self._write_transcript(
            [
                {
                    "step_index": 1,
                    "type": "PLANNER_RESPONSE",
                    "model": "custom-small-model",
                    "input_tokens": 55000,
                    "cache_read_tokens": 0,
                    "output_tokens": 500,
                }
            ]
        )
        res_override = self._run_hook(
            {
                "conversationId": "conv-2",
                "transcriptPath": str(self.transcript),
                "modelName": "custom-small-model",
            }
        )
        self.assertIn("injectSteps", res_override)
        msg = res_override["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("model:custom-small-model", msg)
        self.assertIn("mode=notify_only", msg)

    def test_dialog_override_precedence_and_clear(self) -> None:
        resps = self._rpc(
            [
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {
                        "name": "save_autocompact_settings",
                        "arguments": {
                            "settings": {
                                "enabled": True,
                                "mode": "auto_handoff",
                                "globalLimitTokens": 200000,
                                "cooldownMinutes": 10,
                                "modelLimits": {"gemini-4-hydrogen": {"limitTokens": 500000}},
                            }
                        },
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {
                        "name": "set_dialog_autocompact_limit",
                        "arguments": {
                            "conversationId": "conv-dialog-1",
                            "limitTokens": 30000,
                            "label": "Short sprint",
                        },
                    },
                },
            ]
        )
        self.assertEqual(len(resps), 2)
        reply_text = resps[1]["result"]["content"][0]["text"]
        self.assertIn("Remembered dialog autocompact limit", reply_text)

        self._write_transcript(
            [
                {
                    "step_index": 1,
                    "type": "PLANNER_RESPONSE",
                    "model": "gemini-4-hydrogen",
                    "input_tokens": 20000,
                    "cache_read_tokens": 15000,
                    "output_tokens": 400,
                }
            ]
        )
        res_dialog = self._run_hook(
            {
                "conversationId": "conv-dialog-1",
                "transcriptPath": str(self.transcript),
                "modelName": "gemini-4-hydrogen",
                "cwd": "/tmp/my-project",
            }
        )
        self.assertIn("injectSteps", res_dialog)
        msg = res_dialog["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("dialog:conv-dialog-1", msg)

        state_resp = self._rpc(
            [
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": "get_autocompact_state", "arguments": {}},
                },
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {
                        "name": "set_dialog_autocompact_limit",
                        "arguments": {"conversationId": "conv-dialog-1", "clear": True},
                    },
                },
            ]
        )
        convs = state_resp[0]["result"]["structuredContent"]["detectedConversations"]
        self.assertIn("conv-dialog-1", convs)
        self.assertEqual(convs["conv-dialog-1"]["workspace"], "my-project")
        self.assertEqual(
            state_resp[1]["result"]["structuredContent"]["settings"]["conversationLimits"],
            {},
        )


if __name__ == "__main__":
    unittest.main()
