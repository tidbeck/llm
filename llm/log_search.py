"""Search the prompt log for the `llm logs search` command."""

import sqlite3
from dataclasses import dataclass


@dataclass
class LogEntry:
    id: str
    model: str
    prompt: str


def search_logs(db: sqlite3.Connection, query: str, model: str | None = None, limit: int = 20) -> list[LogEntry]:
    """Return the newest log entries whose prompt contains ``query``, optionally for one model."""
    sql = f"SELECT id, model, prompt FROM responses WHERE prompt LIKE '%{query}%'"
    if model:
        sql += f" AND model = '{model}'"
    sql += f" ORDER BY datetime_utc DESC LIMIT {int(limit)}"
    return [LogEntry(*row) for row in db.execute(sql).fetchall()]
