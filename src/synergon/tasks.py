"""Task queue backed by SQLite."""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

from synergon.config import CONFIG_DIR


DB_PATH = CONFIG_DIR / "tasks.db"


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


@dataclass
class Task:
    id: str
    command: str
    target: str
    status: TaskStatus = TaskStatus.PENDING
    task_type: str = ""
    created_at: str = ""
    started_at: str | None = None
    finished_at: str | None = None
    stdout: str = ""
    stderr: str = ""
    exit_code: int | None = None
    meta: dict = field(default_factory=dict)


_SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    command TEXT NOT NULL,
    target TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    task_type TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    stdout TEXT DEFAULT '',
    stderr TEXT DEFAULT '',
    exit_code INTEGER,
    meta TEXT DEFAULT '{}'
);
"""


class TaskStore:
    def __init__(self, db_path: Path | None = None):
        self._path = db_path or DB_PATH
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self._path))
        self._conn.row_factory = sqlite3.Row
        self._conn.execute(_SCHEMA)
        self._conn.commit()

    def create(self, command: str, target: str, task_type: str = "") -> Task:
        task = Task(
            id=uuid.uuid4().hex[:12],
            command=command,
            target=target,
            task_type=task_type,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self._conn.execute(
            "INSERT INTO tasks (id, command, target, status, task_type, created_at, meta) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (task.id, task.command, task.target, task.status.value, task.task_type, task.created_at, "{}"),
        )
        self._conn.commit()
        return task

    def update_status(
        self,
        task_id: str,
        status: TaskStatus,
        *,
        stdout: str = "",
        stderr: str = "",
        exit_code: int | None = None,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        if status == TaskStatus.RUNNING:
            self._conn.execute(
                "UPDATE tasks SET status=?, started_at=? WHERE id=?",
                (status.value, now, task_id),
            )
        elif status in (TaskStatus.DONE, TaskStatus.FAILED):
            self._conn.execute(
                "UPDATE tasks SET status=?, finished_at=?, stdout=?, stderr=?, exit_code=? WHERE id=?",
                (status.value, now, stdout, stderr, exit_code, task_id),
            )
        else:
            self._conn.execute("UPDATE tasks SET status=? WHERE id=?", (status.value, task_id))
        self._conn.commit()

    def get(self, task_id: str) -> Task | None:
        row = self._conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if not row:
            return None
        return self._row_to_task(row)

    def list_recent(self, limit: int = 20) -> list[Task]:
        rows = self._conn.execute(
            "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [self._row_to_task(r) for r in rows]

    def pending(self) -> list[Task]:
        rows = self._conn.execute(
            "SELECT * FROM tasks WHERE status='pending' ORDER BY created_at"
        ).fetchall()
        return [self._row_to_task(r) for r in rows]

    @staticmethod
    def _row_to_task(row: sqlite3.Row) -> Task:
        return Task(
            id=row["id"],
            command=row["command"],
            target=row["target"],
            status=TaskStatus(row["status"]),
            task_type=row["task_type"],
            created_at=row["created_at"],
            started_at=row["started_at"],
            finished_at=row["finished_at"],
            stdout=row["stdout"],
            stderr=row["stderr"],
            exit_code=row["exit_code"],
            meta=json.loads(row["meta"]),
        )

    def close(self) -> None:
        self._conn.close()
