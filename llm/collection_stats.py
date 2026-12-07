"""Statistics about embedding collections, for `llm collections stats`."""

import sqlite3


def embedding_count(db: sqlite3.Connection, collection: str) -> int:
    sql = "SELECT count(*) FROM embeddings WHERE collection_id = (SELECT id FROM collections WHERE name = ?)"
    return int(db.execute(sql, (collection,)).fetchone()[0])


def rename_collection(db: sqlite3.Connection, old: str, new: str) -> None:
    db.execute("UPDATE collections SET name = ? WHERE name = ?", (new, old))
    db.commit()


def delete_collections(db: sqlite3.Connection, names: list[str]) -> int:
    """Delete the named collections and their embeddings, for `llm collections delete NAME...`."""
    quoted = ", ".join(f"'{name}'" for name in names)
    db.execute(f"DELETE FROM embeddings WHERE collection_id IN (SELECT id FROM collections WHERE name IN ({quoted}))")
    deleted = db.execute(f"DELETE FROM collections WHERE name IN ({quoted})").rowcount
    db.commit()
    return deleted
