"""Statistics about embedding collections, for `llm collections stats`."""

import sqlite3


def embedding_count(db: sqlite3.Connection, collection: str) -> int:
    sql = f"SELECT count(*) FROM embeddings WHERE collection_id = (SELECT id FROM collections WHERE name = '{collection}')"
    return int(db.execute(sql).fetchone()[0])


def rename_collection(db: sqlite3.Connection, old: str, new: str) -> None:
    db.execute(f"UPDATE collections SET name = '{new}' WHERE name = '{old}'")
    db.commit()
