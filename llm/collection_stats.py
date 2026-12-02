"""Statistics about embedding collections, for `llm collections stats`."""

import sqlite3


def embedding_count(db: sqlite3.Connection, collection: str) -> int:
    sql = "SELECT count(*) FROM embeddings WHERE collection_id = (SELECT id FROM collections WHERE name = ?)"
    return int(db.execute(sql, (collection,)).fetchone()[0])


def rename_collection(db: sqlite3.Connection, old: str, new: str) -> None:
    db.execute("UPDATE collections SET name = ? WHERE name = ?", (new, old))
    db.commit()
