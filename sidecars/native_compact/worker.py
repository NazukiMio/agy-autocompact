"""Run native compaction jobs with credentials supplied by Antigravity."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from lib.native_compact import NativeCompact, dispatch
    from lib.store import get_data_dir, write_json

    try:
        client = NativeCompact(os.environ)
    except ValueError:
        sys.exit(0)

    root = get_data_dir()
    next_heartbeat = 0.0
    while True:
        now = time.monotonic()
        if now >= next_heartbeat:
            write_json(root / "compact-worker.json", {"activeAt": time.time()})
            next_heartbeat = now + 5
        for job in sorted((root / "compact-queue").glob("*.json")):
            dispatch(root, job, client)
        time.sleep(2)
