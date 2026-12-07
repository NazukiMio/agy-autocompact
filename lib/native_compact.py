"""Queue native compaction at an idle turn boundary and dispatch through the Sidecar."""

from __future__ import annotations

import fcntl
import http.client
import json
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from lib.store import (
    conversation_record,
    load_settings,
    read_json,
    resolve_limit,
    valid_conversation_id,
    write_json,
)
from lib.usage import Usage, read_usage

JOB_TTL = 45
_SERVICE = "/exa.language_server_pb.LanguageServerService/"
_TRANSPORT_ERRORS = (ValueError, OSError, http.client.HTTPException)


class NativeCompact:
    def __init__(self, environment: Mapping[str, str]) -> None:
        address = environment.get("ANTIGRAVITY_LS_ADDRESS", "")
        target = urlsplit(address if "://" in address else "//" + address)
        csrf = environment.get("ANTIGRAVITY_CSRF_TOKEN")
        if (
            target.scheme not in ("", "http")
            or target.hostname not in ("127.0.0.1", "localhost", "::1")
            or not target.port
            or not csrf
            or target.username is not None
            or target.password is not None
            or target.path not in ("", "/")
            or target.query
            or target.fragment
        ):
            raise ValueError("Antigravity did not grant a local Sidecar connection.")
        self.host = "127.0.0.1" if target.hostname == "localhost" else target.hostname
        self.port = target.port
        self._csrf = csrf

    def _call(self, method: str, payload: dict[str, Any]) -> dict[str, Any]:
        connection = http.client.HTTPConnection(self.host, self.port, timeout=8)
        try:
            connection.request(
                "POST",
                _SERVICE + method,
                json.dumps(payload),
                {
                    "Content-Type": "application/json",
                    "Connect-Protocol-Version": "1",
                    "x-codeium-csrf-token": self._csrf,
                    "x-antigravity-csrf-token": self._csrf,
                },
            )
            response = connection.getresponse()
            if response.status != 200:
                raise ValueError(f"Native command request returned HTTP {response.status}.")
            raw = response.read(2 * 1024 * 1024 + 1)
            if len(raw) > 2 * 1024 * 1024:
                raise ValueError("Native command response is too large.")
            result = json.loads(raw)
            if not isinstance(result, dict):
                raise ValueError("Invalid native command response.")
            return result
        finally:
            connection.close()

    def find_command(self, conversation_id: str) -> dict[str, Any]:
        commands = self._call("GetSlashCommands", {"cascadeId": conversation_id}).get("commands")
        if isinstance(commands, list):
            for command in commands:
                info = command.get("info") if isinstance(command, dict) else None
                if (
                    isinstance(info, dict)
                    and info.get("name") == "compact"
                    and info.get("type") == "SLASH_COMMAND_TYPE_SYSTEM"
                ):
                    return info
        raise ValueError("This Antigravity session did not offer native Compact.")

    def submit(self, conversation_id: str, info: dict[str, Any]) -> None:
        self._call(
            "SendUserCascadeMessage",
            {
                "cascadeId": conversation_id,
                "items": [{"item": {"slashCommand": {"info": info}}}],
                "deliveryStrategy": "MESSAGE_DELIVERY_STRATEGY_WHEN_IDLE",
            },
        )


def _sample(root: Path, cid: str) -> tuple[Usage, int | None]:
    settings = load_settings(root)
    if not settings["automatic"]:
        return Usage(), None
    row = conversation_record(root, cid)
    usage = read_usage(str(row.get("transcript") or ""))
    limit, _ = resolve_limit(
        settings, cid, usage.model or str(row.get("model") or ""), row.get("enrollment")
    )
    return usage, limit


def _already_attempted(last: dict[str, Any], step: int, limit: int) -> bool:
    return last.get("step") == step or (
        last.get("limit") == limit
        and last.get("rearmed") is not True
        and last.get("status") != "unavailable"
    )


def _job_due(root: Path, cid: str, job: dict[str, Any]) -> bool:
    created = job.get("created")
    if not isinstance(created, (int, float)) or not 0 <= time.time() - created <= JOB_TTL:
        return False
    usage, limit = _sample(root, cid)
    return (
        usage.step is not None
        and usage.step == job.get("step")
        and limit is not None
        and limit == job.get("limit")
        and usage.tokens is not None
        and usage.tokens >= limit
    )


@contextmanager
def _locked(root: Path, cid: str) -> Iterator[bool]:
    locks = root / "compact-locks"
    locks.mkdir(parents=True, exist_ok=True)
    with (locks / f"{cid}.lock").open("a", encoding="utf-8") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
        else:
            yield True


def queue_if_due(root: Path, cid: str) -> None:
    if not valid_conversation_id(cid) or not load_settings(root)["automatic"]:
        return
    usage, limit = _sample(root, cid)
    if usage.tokens is None or usage.step is None or limit is None:
        return
    with _locked(root, cid) as acquired:
        if not acquired:
            return
        pending = root / "compact-queue" / f"{cid}.json"
        attempt = root / "compact-attempts" / f"{cid}.json"
        if usage.tokens < limit:
            last = read_json(attempt)
            if last and last.get("rearmed") is not True:
                write_json(attempt, {**last, "rearmed": True})
            pending.unlink(missing_ok=True)
            return
        last = read_json(attempt)
        if _already_attempted(last, usage.step, limit):
            return
        if read_json(pending).get("step") == usage.step:
            return
        write_json(pending, {"step": usage.step, "limit": limit, "created": time.time()})


def dispatch(root: Path, pending: Path, client: NativeCompact) -> None:
    cid = pending.stem
    if not valid_conversation_id(cid):
        return
    with _locked(root, cid) as acquired:
        if not acquired:
            return
        job = read_json(pending)
        pending.unlink(missing_ok=True)
        if not _job_due(root, cid, job):
            return
        attempt = root / "compact-attempts" / f"{cid}.json"
        last = read_json(attempt)
        step, limit = job["step"], job["limit"]
        if _already_attempted(last, step, limit):
            return
        try:
            command = client.find_command(cid)
        except _TRANSPORT_ERRORS:
            write_json(attempt, {"step": step, "limit": limit, "status": "unavailable"})
            return
        if not _job_due(root, cid, job):
            return
        record = {
            "step": step,
            "limit": limit,
            "status": "submitting",
            "requestedAt": time.time(),
        }
        write_json(attempt, record)
        try:
            client.submit(cid, command)
        except _TRANSPORT_ERRORS:
            # A timeout can follow an accepted send. Never blindly resubmit the same job.
            record["status"] = "unconfirmed"
        else:
            record["status"] = "accepted"
        write_json(attempt, record)
