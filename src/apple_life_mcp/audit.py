"""Local SQLite audit log at ~/.apple-life-mcp/audit.db for all mutating MCP tool calls."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def default_audit_db_path() -> Path:
    override = os.environ.get("APPLE_LIFE_MCP_AUDIT_DB", "").strip()
    if override:
        return Path(os.path.expanduser(override))
    return Path.home() / ".apple-life-mcp" / "audit.db"


class AuditLog:
    """Append-only SQLite audit log recording every mutating tool call."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else default_audit_db_path()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.db_path.parent, 0o700)
        except OSError:
            pass

        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp_utc TEXT NOT NULL,
                    tool TEXT NOT NULL,
                    action TEXT NOT NULL,
                    target TEXT NOT NULL,
                    parameters_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    result_summary TEXT NOT NULL,
                    error TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_audit_events_ts ON audit_events(id DESC)"
            )

        try:
            os.chmod(self.db_path, 0o600)
        except OSError:
            pass

    def record(
        self,
        *,
        tool: str,
        action: str,
        target: str = "",
        parameters: dict[str, Any] | None = None,
        status: str = "ok",
        result_summary: str = "",
        error: str = "",
    ) -> int:
        ts = datetime.now(timezone.utc).isoformat()
        params_json = json.dumps(parameters or {}, ensure_ascii=False, default=str)
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO audit_events (
                    timestamp_utc, tool, action, target, parameters_json, status, result_summary, error
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ts,
                    tool,
                    action,
                    target,
                    params_json,
                    status,
                    result_summary[:1000],
                    error[:1000],
                ),
            )
            return int(cur.lastrowid or 0)

    def list_recent(self, limit: int = 20) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 200))
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, timestamp_utc, tool, action, target, parameters_json, status, result_summary, error
                FROM audit_events
                ORDER BY id DESC
                LIMIT ?
                """,
                (safe_limit,),
            ).fetchall()

        events: list[dict[str, Any]] = []
        for row in rows:
            try:
                params = json.loads(row["parameters_json"])
            except json.JSONDecodeError:
                params = {}
            events.append(
                {
                    "id": row["id"],
                    "timestamp_utc": row["timestamp_utc"],
                    "tool": row["tool"],
                    "action": row["action"],
                    "target": row["target"],
                    "parameters": params,
                    "status": row["status"],
                    "result_summary": row["result_summary"],
                    "error": row["error"],
                }
            )
        return events
