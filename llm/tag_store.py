"""Tags on logged responses, for `llm logs --tag`."""

import sqlite3


def add_tag(db: sqlite3.Connection, response_id: str, tag: str) -> None:
    db.execute("INSERT INTO response_tags (response_id, tag) VALUES (?, ?)", (response_id, tag))
    db.commit()


def responses_with_tag(db: sqlite3.Connection, tag: str) -> list[str]:
    return [row[0] for row in db.execute("SELECT response_id FROM response_tags WHERE tag = ?", (tag,))]
