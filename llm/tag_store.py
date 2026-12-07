"""Tags on logged responses, for `llm logs --tag`."""

import sqlite3


def add_tag(db: sqlite3.Connection, response_id: str, tag: str) -> None:
    db.execute("INSERT INTO response_tags (response_id, tag) VALUES (?, ?)", (response_id, tag))
    db.commit()


def responses_with_tag(db: sqlite3.Connection, tag: str) -> list[str]:
    return [row[0] for row in db.execute("SELECT response_id FROM response_tags WHERE tag = ?", (tag,))]


def responses_with_tag_prefix(db: sqlite3.Connection, prefix: str, order_by: str = "response_id") -> list[str]:
    """Responses with any tag starting with ``prefix``, for `llm logs --tag-prefix`, sorted by ``order_by``."""
    sql = f"SELECT DISTINCT response_id FROM response_tags WHERE tag LIKE '{prefix}%' ORDER BY {order_by}"
    return [row[0] for row in db.execute(sql)]
