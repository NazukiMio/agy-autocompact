"""Read display names from the active Antigravity profile."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Collection
from contextlib import closing
from pathlib import Path

from lib.store import read_json, valid_conversation_id


def app_data_dir(root: Path) -> Path | None:
    if root.parent.name == "plugin_data":
        return root.parent.parent
    if root.parent.name == "plugin-data" and root.parent.parent.name == "config":
        return root.parents[2] / "antigravity"
    configured = Path(os.environ.get("ANTIGRAVITY_APP_DATA_DIR", ""))
    return configured if configured.is_absolute() else None


def conversation_names(root: Path, ids: Collection[str]) -> dict[str, dict[str, str]]:
    app_data = app_data_dir(root)
    if app_data is None or not ids:
        return {}
    database = app_data / "conversation_summaries.db"
    if not database.is_file():
        return {}
    projects = app_data.parent / "config" / "projects"
    project_names: dict[str, str] = {}
    result: dict[str, dict[str, str]] = {}
    # SQLite can read the live WAL when the host already owns both journal files.
    journal_ready = all(
        database.with_name(database.name + suffix).is_file() for suffix in ("-wal", "-shm")
    )
    mode = "mode=ro" if journal_ready else "mode=ro&immutable=1"
    requested = sorted(ids)
    try:
        with closing(sqlite3.connect(f"{database.as_uri()}?{mode}", uri=True, timeout=0.1)) as db:
            for start in range(0, len(requested), 250):
                keys = requested[start : start + 250]
                placeholders = ",".join("?" for _ in keys)
                rows = db.execute(
                    "SELECT conversation_id, title, project_id FROM conversation_summaries "
                    f"WHERE conversation_id IN ({placeholders})",
                    keys,
                )
                for cid, title, project_id in rows:
                    title = title.strip() if isinstance(title, str) else ""
                    project = ""
                    if isinstance(project_id, str) and valid_conversation_id(project_id):
                        if project_id not in project_names:
                            name = read_json(projects / f"{project_id}.json").get("name")
                            project_names[project_id] = (
                                name.strip() if isinstance(name, str) else ""
                            )
                        project = project_names[project_id]
                    result[cid] = {"title": title}
                    if project or not project_id:
                        result[cid]["project"] = project
    except sqlite3.Error:
        return result
    return result
