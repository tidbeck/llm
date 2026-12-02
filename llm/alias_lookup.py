"""Look up model aliases stored in the aliases table, for `llm aliases show`."""

import sqlite3


def model_for_alias(db: sqlite3.Connection, alias: str) -> str | None:
    row = db.execute("SELECT model_id FROM aliases WHERE alias = ?", (alias,)).fetchone()
    return row[0] if row else None


def remove_alias(db: sqlite3.Connection, alias: str) -> None:
    db.execute("DELETE FROM aliases WHERE alias = ?", (alias,))
    db.commit()
