"""Exercise the hook and MCP App through their subprocess interfaces."""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from typing import Any
from unittest.mock import patch

from lib.native_compact import NativeCompact, dispatch
from lib.store import file_lock, read_json, set_automatic
from scripts.install import detect_default_target, install, uninstall

ROOT = Path(__file__).resolve().parent.parent


class AutocompactTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.data = self.root / "data"
        self.environment = {**os.environ, "PLUGIN_DATA": str(self.data)}

    def _invoke(self, script: str, request: dict[str, Any]) -> dict[str, Any]:
        proc = subprocess.run(
            [sys.executable, str(ROOT / script)],
            input=json.dumps(request) + "\n",
            text=True,
            capture_output=True,
            env=self.environment,
            check=True,
        )
        result: dict[str, Any] = json.loads(proc.stdout)
        return result

    def _rpc(self, method: str, **params: Any) -> dict[str, Any]:
        return self._invoke(
            "server/autocompact_mcp.py",
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": method,
                "params": params,
            },
        )

    def _tool(self, name: str, **arguments: Any) -> dict[str, Any]:
        result: dict[str, Any] = self._rpc("tools/call", name=name, arguments=arguments)["result"]
        return result

    def _settings(self, scope: str, key: str, tokens: int | None) -> None:
        self._tool("set_autocompact_limit", scope=scope, key=key, tokens=tokens)

    def _state(self, cid: str = "demo") -> dict[str, Any]:
        result = self._tool("get_autocompact_state", conversationId=cid)
        state: dict[str, Any] = result["structuredContent"]
        return state

    def _hook(self, event: str, cid: str = "demo", text: str = "Hello") -> dict[str, Any]:
        return self._invoke(
            "scripts/check_context.py",
            {
                "hookEventName": event,
                "conversationId": cid,
                "transcriptPath": str(self.root / f"{cid}.jsonl"),
                "lastUserInput": text,
                "modelName": "test-model",
            },
        )

    def _append(self, entry: dict[str, Any], cid: str = "demo") -> None:
        with (self.root / f"{cid}.jsonl").open("a", encoding="utf-8") as transcript:
            transcript.write(json.dumps(entry) + "\n")

    def test_silent_measurement_and_checkpoint(self) -> None:
        self._settings("conversation", "demo", 22_000)
        self.assertEqual(self._hook("PreInvocation"), {})
        self._append(
            {
                "type": "PLANNER_RESPONSE",
                "status": "DONE",
                "input_tokens": 9_000,
                "cache_read_tokens": 15_000,
                "output_tokens": 500,
                "content": "private",
            }
        )
        self.assertEqual(self._hook("PreInvocation"), {})
        state = self._state()
        self.assertEqual(state["conversation"]["tokens"], 24_000)
        self.assertEqual(state["conversation"]["threshold"], 22_000)
        self.assertNotIn("private", json.dumps(state))
        self.assertNotIn(".jsonl", json.dumps(state))
        self._append({"type": "CHECKPOINT", "status": "CANCELED", "input_tokens": 30_000})
        self.assertEqual(self._state()["conversation"]["tokens"], 24_000)
        self._append({"type": "CHECKPOINT", "status": "DONE", "input_tokens": 33_000})
        self.assertTrue(self._state()["conversation"]["compacted"])
        self.assertIsNone(self._state()["conversation"]["tokens"])
        self._append({"type": "PLANNER_RESPONSE", "status": "DONE", "input_tokens": 11_000})
        self.assertEqual(self._state()["conversation"]["tokens"], 11_000)
        self.assertFalse(self._state()["conversation"]["compacted"])

    def test_global_enrollment_and_threshold_precedence(self) -> None:
        self._hook("SessionStart", "old")
        self._settings("global", "", 25_000)
        self._settings("model", "test-model", 30_000)
        self._append({"type": "PLANNER_RESPONSE", "input_tokens": 500}, "resumed")
        self._hook("SessionStart", "resumed")
        self._hook("SessionStart", "new")
        self.assertIsNone(self._state("old")["conversation"]["threshold"])
        self.assertIsNone(self._state("resumed")["conversation"]["threshold"])
        self.assertEqual(self._state("new")["conversation"]["source"], "model")
        self._settings("model", "test-model", None)
        self.assertEqual(self._state("new")["conversation"]["threshold"], 25_000)
        self._settings("global", "", 40_000)
        self.assertEqual(self._state("new")["conversation"]["threshold"], 40_000)
        self._settings("conversation", "new", 32_000)
        self._settings("global", "", None)
        self.assertEqual(self._state("new")["conversation"]["threshold"], 32_000)
        self._settings("conversation", "new", None)
        self._settings("global", "", 20_000)
        self._hook("SessionStart", "new")
        self.assertIsNone(self._state("new")["conversation"]["threshold"])

    def test_model_only_and_legacy_default_do_not_enroll(self) -> None:
        self.data.mkdir()
        (self.data / "settings.json").write_text(
            json.dumps(
                {
                    "enabled": True,
                    "globalLimitTokens": 200_000,
                    "mode": "cdp_auto",
                    "modelLimits": {"test-model": {"limitTokens": 30_000}},
                    "conversationLimits": {"manual": {"limitTokens": 15_000}},
                }
            )
        )
        self._hook("SessionStart")
        state = self._state()
        self.assertIsNone(state["globalLimitTokens"])
        self.assertIsNone(state["conversation"]["threshold"])
        self.assertEqual(state["modelLimits"], {"test-model": 30_000})
        self.assertEqual(self._state("manual")["conversation"]["threshold"], 15_000)
        self._settings("global", "", 200_000)
        self._hook("SessionStart", "new")
        self.assertEqual(self._state("new")["conversation"]["threshold"], 30_000)

    def test_large_tool_output_keeps_last_usage_and_does_not_enroll_resumed_chat(self) -> None:
        self._settings("global", "", 25_000)
        self._append({"type": "PLANNER_RESPONSE", "input_tokens": 30_000})
        self._append({"type": "TOOL_RESULT", "content": "a" * 600_000})
        self._hook("SessionStart")
        conversation = self._state()["conversation"]
        self.assertEqual(conversation["tokens"], 30_000)
        self.assertIsNone(conversation["threshold"])

    def test_status_uses_the_same_model_fallback_as_the_panel(self) -> None:
        self._settings("global", "", 25_000)
        self._settings("model", "test-model", 30_000)
        self._hook("SessionStart")
        self._append({"type": "CHECKPOINT", "status": "DONE"})
        response = self._invoke(
            "scripts/check_context.py",
            {
                "hookEventName": "PreInvocation",
                "conversationId": "demo",
                "lastUserInput": "/autocompact status",
                "modelName": "auto",
            },
        )
        self.assertEqual(self._state()["conversation"]["threshold"], 30_000)
        self.assertIn("30,000", response["injectSteps"][0]["systemMessage"]["systemMessage"])

    def test_manual_commands_are_explicit_and_local(self) -> None:
        response = self._hook("PreInvocation", text="<USER_REQUEST>/autocompact 28k</USER_REQUEST>")
        self.assertNotIn("terminationBehavior", response)
        self.assertNotIn("errorMessage", response["injectSteps"][0])
        self.assertIn("28,000", response["injectSteps"][0]["systemMessage"]["systemMessage"])
        self.assertEqual(self._state()["conversation"]["threshold"], 28_000)
        self.assertEqual(self._hook("PreInvocation", text="/compact"), {})
        self.assertEqual(self._hook("PreInvocation", text="Example\n/autocompact 3k"), {})
        self.assertEqual(
            self._hook(
                "PreInvocation", text="Example <USER_REQUEST>/autocompact 3k</USER_REQUEST>"
            ),
            {},
        )
        reply = self._hook(
            "PreInvocation",
            text=(
                "<USER_REQUEST>/autocompact status</USER_REQUEST>"
                "<ADDITIONAL_METADATA>example</ADDITIONAL_METADATA>"
            ),
        )
        self.assertIn("Autocompact", reply["injectSteps"][0]["systemMessage"]["systemMessage"])
        follow_up = self._invoke(
            "scripts/check_context.py",
            {
                "hookEventName": "PreInvocation",
                "conversationId": "demo",
                "lastUserInput": "/autocompact reset",
                "invocationNum": 1,
            },
        )
        self.assertEqual(follow_up, {})
        self.assertEqual(self._state()["conversation"]["threshold"], 28_000)
        self._hook("PreInvocation", text="/autocompact 999999999m")
        self.assertEqual(self._state()["conversation"]["threshold"], 28_000)
        self._hook("PreInvocation", text="/autocompact reset")
        self.assertIsNone(self._state()["conversation"]["threshold"])

    def test_panel_contract_and_validation(self) -> None:
        names = {tool["name"]: tool for tool in self._rpc("tools/list")["result"]["tools"]}
        self.assertEqual(
            set(names),
            {
                "get_autocompact_state",
                "set_autocompact_limit",
                "set_autocompact_automatic",
                "set_autocompact_language",
                "open_autocompact_settings",
            },
        )
        self.assertEqual(names["get_autocompact_state"]["_meta"]["ui"]["visibility"], ["app"])
        resource = self._rpc("resources/read", uri="ui://autocompact/settings.html")["result"][
            "contents"
        ][0]
        self.assertIn('role="progressbar"', resource["text"])
        self.assertIn('id="language"', resource["text"])
        self.assertIn('id="compactHelp"', resource["text"])
        self.assertNotIn('id="copy"', resource["text"])
        self.assertIn("简体中文", resource["text"])
        self.assertIn("Español", resource["text"])
        self.assertNotIn("ui/message", resource["text"])
        invalid = self._rpc(
            "tools/call",
            name="set_autocompact_limit",
            arguments={
                "scope": "conversation",
                "key": "../other",
                "tokens": 30_000,
            },
        )
        self.assertIn("error", invalid)

    def test_panel_language_preference_persists(self) -> None:
        self.assertEqual(self._state()["language"], "auto")
        updated = self._tool("set_autocompact_language", language="zh", conversationId="demo")
        self.assertEqual(updated["structuredContent"]["language"], "zh")
        self.assertEqual(self._state()["language"], "zh")
        updated = self._tool("set_autocompact_language", language="es", conversationId="demo")
        self.assertEqual(updated["structuredContent"]["language"], "es")
        invalid = self._rpc(
            "tools/call",
            name="set_autocompact_language",
            arguments={"language": "fr"},
        )
        self.assertIn("error", invalid)
        self.assertEqual(self._state()["language"], "es")
        updated = self._tool("set_autocompact_language", language="auto", conversationId="demo")
        self.assertEqual(updated["structuredContent"]["language"], "auto")
        (self.data / "settings.json").write_text(json.dumps({"language": "invalid"}))
        self.assertEqual(self._state()["language"], "auto")

    def test_panel_follows_native_context_and_resolves_conversation_names(self) -> None:
        app_data = self.root / "antigravity"
        logs = app_data / "brain/active/.system_generated/logs"
        logs.mkdir(parents=True)
        (logs / "transcript_full.jsonl").write_text(
            '{"type":"PLANNER_RESPONSE","input_tokens":23000}\n'
        )
        projects = self.root / "config/projects"
        projects.mkdir(parents=True)
        (projects / "alpha.json").write_text('{"name":"Actual Project Name"}')
        with closing(sqlite3.connect(app_data / "conversation_summaries.db")) as db:
            db.execute("CREATE TABLE conversation_summaries (conversation_id, title, project_id)")
            db.executemany(
                "INSERT INTO conversation_summaries VALUES (?, ?, ?)",
                [("active", "Active chat", "alpha"), ("other", "Other chat", "")],
            )
            db.commit()
        self.environment["ANTIGRAVITY_APP_DATA_DIR"] = str(app_data)
        self._hook("SessionStart", "other")
        meta = {"antigravity.google/conversation_id": "active"}
        response = self._rpc("tools/call", name="get_autocompact_state", _meta=meta)
        state = response["result"]["structuredContent"]
        self.assertEqual(state["conversationId"], "active")
        self.assertEqual(state["conversation"]["title"], "Active chat")
        self.assertEqual(state["conversation"]["project"], "Actual Project Name")
        self.assertEqual(state["conversation"]["tokens"], 23_000)
        self.assertEqual(state["conversations"]["other"]["title"], "Other chat")
        self._hook("SessionStart", "active")
        self.assertEqual(self._state("active")["conversation"]["tokens"], 23_000)
        switched = self._rpc(
            "tools/call",
            name="get_autocompact_state",
            _meta={"antigravity.google/conversation_id": "other"},
        )
        self.assertEqual(switched["result"]["structuredContent"]["conversationId"], "other")
        selected = self._rpc(
            "tools/call",
            name="get_autocompact_state",
            arguments={"conversationId": "other"},
            _meta=meta,
        )
        self.assertEqual(selected["result"]["structuredContent"]["conversationId"], "other")
        stale = self._rpc(
            "tools/call",
            name="set_autocompact_limit",
            _meta=meta,
            arguments={
                "scope": "conversation",
                "key": "other",
                "tokens": 30_000,
                "followActive": True,
            },
        )
        self.assertIn("error", stale)
        self.assertIsNone(self._state("other")["conversation"]["override"])

    def test_panel_reads_native_context_without_changing_trigger_usage(self) -> None:
        def varint(value: int) -> bytes:
            encoded = bytearray()
            while value >= 128:
                encoded.append((value & 127) | 128)
                value >>= 7
            encoded.append(value)
            return bytes(encoded)

        def field(number: int, value: int | bytes) -> bytes:
            if isinstance(value, int):
                return varint(number << 3) + varint(value)
            return varint((number << 3) | 2) + varint(len(value)) + value

        def sample(used: int, checkpoint: int, breakdown: bytes = b"") -> bytes:
            window = field(1, used) + field(4, 512_000)
            if breakdown:
                window += field(3, breakdown)
            start = field(2, checkpoint) + field(10, window)
            return field(1, field(9, start))

        def group(name: bytes, tokens: int, child: bytes) -> bytes:
            item = field(1, child) + field(3, tokens)
            return field(1, field(1, name) + field(4, tokens) + field(5, item))

        self._hook("SessionStart", "demo")
        self._append({"step_index": 1, "type": "PLANNER_RESPONSE", "input_tokens": 25_000})
        self._settings("conversation", "demo", 40_000)
        app_data = self.root / "antigravity"
        directory = app_data / "conversations"
        directory.mkdir(parents=True)
        self.environment["ANTIGRAVITY_APP_DATA_DIR"] = str(app_data)
        database = directory / "demo.db"
        groups = (
            field(2, 35_000)
            + group(b"Tools", 20_000, b"example_tool")
            + group(b"Chat Messages", 12_000, b"private message preview")
        )
        with closing(sqlite3.connect(database)) as db:
            db.execute("CREATE TABLE gen_metadata (idx INTEGER PRIMARY KEY, data BLOB)")
            db.execute("INSERT INTO gen_metadata VALUES (?, ?)", (1, sample(35_000, 1, groups)))
            db.commit()
            state = self._state()["conversation"]
            self.assertEqual(state["tokens"], 25_000)
            self.assertEqual(state["threshold"], 40_000)
            context = state["contextWindow"]
            self.assertEqual(context["used"], 35_000)
            self.assertEqual(context["budget"], 512_000)
            self.assertTrue(context["breakdownCurrent"])
            self.assertEqual(
                context["groups"],
                [
                    {
                        "id": "tools",
                        "tokens": 20_000,
                        "items": [
                            {"name": "example_tool", "tokens": 20_000},
                        ],
                    },
                    {"id": "messages", "tokens": 12_000, "items": []},
                    {"id": "other", "tokens": 3_000, "items": []},
                ],
            )
            db.execute("INSERT INTO gen_metadata VALUES (?, ?)", (2, sample(36_000, 1)))
            db.commit()
            context = self._state()["conversation"]["contextWindow"]
            self.assertEqual((context["used"], context["breakdownTokens"]), (36_000, 35_000))
            self.assertFalse(context["breakdownCurrent"])
            db.execute("INSERT INTO gen_metadata VALUES (?, ?)", (3, sample(18_000, 2)))
            db.commit()
            context = self._state()["conversation"]["contextWindow"]
            self.assertEqual(context["used"], 18_000)
            self.assertEqual(context["groups"], [])

        self._append({"step_index": 2, "type": "CHECKPOINT", "status": "DONE"})
        self.assertIsNone(self._state()["conversation"]["contextWindow"])

    def test_idle_automatic_compact_submits_only_once_until_usage_falls(self) -> None:
        self._settings("conversation", "demo", 22_000)
        set_automatic(self.data, True)
        self._append({"step_index": 1, "type": "PLANNER_RESPONSE", "input_tokens": 30_000})
        request = {
            "hookEventName": "Stop",
            "conversationId": "demo",
            "transcriptPath": str(self.root / "demo.jsonl"),
            "lastUserInput": "Continue",
            "terminationReason": "NO_TOOL_CALL",
            "fullyIdle": False,
        }
        job = self.data / "compact-queue" / "demo.json"
        self.assertEqual(self._invoke("scripts/check_context.py", request), {})
        self.assertFalse(job.exists())
        request["fullyIdle"] = True
        self.assertEqual(self._invoke("scripts/check_context.py", request), {})
        self.assertTrue(job.exists())
        client = NativeCompact(
            {
                "ANTIGRAVITY_LS_ADDRESS": "127.0.0.1:12345",
                "ANTIGRAVITY_CSRF_TOKEN": "test-only",
            }
        )
        command = {"name": "compact", "type": "SLASH_COMMAND_TYPE_SYSTEM"}
        with (
            patch.object(client, "find_command", return_value=command),
            patch.object(client, "submit") as send,
        ):
            dispatch(self.data, job, client)
            send.assert_called_once_with("demo", command)
        self.assertEqual(read_json(self.data / "compact-attempts/demo.json")["status"], "accepted")
        self._append({"step_index": 2, "type": "CHECKPOINT", "status": "DONE"})
        self._append({"step_index": 3, "type": "PLANNER_RESPONSE", "input_tokens": 26_000})
        self._invoke("scripts/check_context.py", request)
        self.assertFalse(job.exists())
        self._append({"step_index": 4, "type": "PLANNER_RESPONSE", "input_tokens": 21_000})
        self._invoke("scripts/check_context.py", request)
        self._append({"step_index": 5, "type": "PLANNER_RESPONSE", "input_tokens": 24_000})
        self._invoke("scripts/check_context.py", request)
        self.assertTrue(job.exists())
        with (
            patch.object(client, "find_command", side_effect=TimeoutError),
            patch.object(client, "submit") as send,
        ):
            dispatch(self.data, job, client)
            send.assert_not_called()
        self.assertEqual(
            read_json(self.data / "compact-attempts/demo.json")["status"], "unavailable"
        )
        self._append({"step_index": 6, "type": "PLANNER_RESPONSE", "input_tokens": 24_500})
        self._invoke("scripts/check_context.py", request)
        self.assertTrue(job.exists())

        def find_then_disable(_: str) -> dict[str, str]:
            set_automatic(self.data, False)
            return command

        with (
            patch.object(client, "find_command", side_effect=find_then_disable),
            patch.object(client, "submit") as send,
        ):
            dispatch(self.data, job, client)
            send.assert_not_called()

    def test_native_dispatch_uses_registered_system_scope_item(self) -> None:
        client = NativeCompact(
            {
                "ANTIGRAVITY_LS_ADDRESS": "127.0.0.1:12345",
                "ANTIGRAVITY_CSRF_TOKEN": "test-only",
            }
        )
        command = {"name": "compact", "type": "SLASH_COMMAND_TYPE_SYSTEM"}
        registry = {"commands": [{"title": "compact", "info": command}]}
        with patch.object(client, "_call", side_effect=[registry, {}]) as call:
            client.submit("demo", client.find_command("demo"))
        self.assertEqual(
            call.call_args_list[1].args,
            (
                "SendUserCascadeMessage",
                {
                    "cascadeId": "demo",
                    "items": [{"item": {"slashCommand": {"info": command}}}],
                    "deliveryStrategy": "MESSAGE_DELIVERY_STRATEGY_WHEN_IDLE",
                },
            ),
        )

    def test_file_lock_contention_and_release(self) -> None:
        lock_path = self.root / "locks" / "sample.lock"
        with file_lock(lock_path, blocking=False) as first:
            self.assertTrue(first)
            with file_lock(lock_path, blocking=False) as second:
                self.assertFalse(second)
        with file_lock(lock_path, blocking=False) as reacquired:
            self.assertTrue(reacquired)

    def test_cross_platform_installer_and_windows_manifest_adaptation(self) -> None:
        home = self.root / "home"
        profile_plugins = (
            home / ".antigravity-profiles" / "pro2" / "home" / ".gemini" / "config" / "plugins"
        )
        profile_plugins.mkdir(parents=True)
        self.assertEqual(detect_default_target(home=home, env={}), profile_plugins)
        self.assertEqual(
            detect_default_target(
                home=home,
                env={"ANTIGRAVITY_PLUGINS_DIR": str(self.root / "custom")},
            ),
            self.root / "custom",
        )

        unix_target = self.root / "unix-plugins"
        unix_installed = install(ROOT, unix_target, adapt_windows=False)
        self.assertEqual(
            read_json(unix_installed / "mcp_config.json")["mcpServers"]["autocompact"]["command"],
            "python3",
        )

        win_target = self.root / "win-plugins"
        win_python = r"C:\Program Files\Python312\python.exe"
        win_installed = install(ROOT, win_target, adapt_windows=True, python_executable=win_python)
        self.assertEqual(
            read_json(win_installed / "mcp_config.json")["mcpServers"]["autocompact"]["command"],
            win_python,
        )
        self.assertEqual(
            read_json(win_installed / "sidecars" / "native_compact" / "sidecar.json")["command"],
            win_python,
        )
        hooks = read_json(win_installed / "hooks.json")["autocompact-monitor"]
        self.assertEqual(
            hooks["SessionStart"][0]["command"],
            f'"{win_python}" ./scripts/check_context.py',
        )
        self.assertEqual(
            read_json(ROOT / "mcp_config.json")["mcpServers"]["autocompact"]["command"],
            "python3",
        )

        self.assertEqual(uninstall(win_target), win_installed)
        self.assertFalse(win_installed.exists())
        self.assertIsNone(uninstall(win_target))


if __name__ == "__main__":
    unittest.main()
