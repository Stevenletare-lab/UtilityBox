"""Processing history in SQLite. Stores file *names and paths* only, never file contents."""
from __future__ import annotations

import contextlib
import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import platform_utils as pu


@dataclass
class HistoryEntry:
    id: int
    ts: str
    tool_id: str
    tool_name: str
    inputs: list[str]
    outputs: list[str]
    status: str
    message: str


class History:
    def __init__(self, path: Path | None = None, enabled: bool = True):
        self.path = path or (pu.data_dir() / "history.db")
        self.enabled = enabled
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS jobs(
                id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, tool_id TEXT NOT NULL,
                tool_name TEXT NOT NULL, inputs TEXT NOT NULL, outputs TEXT NOT NULL,
                status TEXT NOT NULL, message TEXT NOT NULL DEFAULT '')""")

    @contextlib.contextmanager
    def _conn(self):
        # one short-lived connection per call: safe across threads, no file lock left open (matters on Windows)
        c = sqlite3.connect(self.path, timeout=10)
        try:
            with c:
                yield c
        finally:
            c.close()

    def add(self, tool_id: str, tool_name: str, inputs: list[str], outputs: list[str],
            status: str, message: str = "") -> None:
        if not self.enabled:
            return
        with self._conn() as c:
            c.execute("INSERT INTO jobs(ts,tool_id,tool_name,inputs,outputs,status,message) VALUES(?,?,?,?,?,?,?)",
                      (datetime.now().isoformat(timespec="seconds"), tool_id, tool_name,
                       json.dumps([Path(i).name for i in inputs][:50]),
                       json.dumps([str(o) for o in outputs][:50]), status, message[:300]))

    def recent(self, limit: int = 100) -> list[HistoryEntry]:
        with self._conn() as c:
            rows = c.execute("SELECT id,ts,tool_id,tool_name,inputs,outputs,status,message FROM jobs "
                             "ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [HistoryEntry(r[0], r[1], r[2], r[3], json.loads(r[4]), json.loads(r[5]), r[6], r[7]) for r in rows]

    def clear(self) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM jobs")
        c2 = sqlite3.connect(self.path)
        try:
            c2.execute("VACUUM")
        finally:
            c2.close()
