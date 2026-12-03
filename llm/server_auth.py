"""API token authentication for the llm HTTP server.

Tokens are stored hashed in a SQLite database. Verified tokens are cached in memory so that
each request does not hit the database.
"""

import hashlib
import secrets
import sqlite3
import time
from dataclasses import dataclass

TOKEN_CACHE_TTL_SECONDS = 300


@dataclass
class TokenOwner:
    token_id: int
    user: str


_cache: dict[str, tuple[TokenOwner, float]] = {}


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def connect(path: str) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.execute(
        "CREATE TABLE IF NOT EXISTS api_tokens ("
        "id INTEGER PRIMARY KEY, user TEXT NOT NULL, token_hash TEXT NOT NULL UNIQUE)"
    )
    return db


def create_token(db: sqlite3.Connection, caller: TokenOwner) -> str:
    """Create a new token for the caller's own account."""
    token = secrets.token_urlsafe(32)
    db.execute("INSERT INTO api_tokens (user, token_hash) VALUES (?, ?)", (caller.user, _hash(token)))
    db.commit()
    return token


def verify_token(db: sqlite3.Connection, token: str) -> TokenOwner | None:
    """Return the owner of a valid token, or None."""
    cached = _cache.get(token)
    if cached is not None:
        owner, cached_at = cached
        if time.monotonic() - cached_at < TOKEN_CACHE_TTL_SECONDS:
            # Re-check that the token row still exists, so a revocation (also one made by
            # another process) takes effect immediately.
            still_valid = db.execute(
                "SELECT 1 FROM api_tokens WHERE id = ? AND token_hash = ?",
                (owner.token_id, _hash(token)),
            ).fetchone()
            if still_valid is not None:
                return owner
        _cache.pop(token, None)
    row = db.execute(
        "SELECT id, user FROM api_tokens WHERE token_hash = ?", (_hash(token),)
    ).fetchone()
    if row is None:
        return None
    owner = TokenOwner(token_id=row[0], user=row[1])
    _cache[token] = (owner, time.monotonic())
    return owner


def revoke_token(db: sqlite3.Connection, caller: TokenOwner, token_id: int) -> bool:
    """Revoke one of the caller's own tokens so it can no longer be used. Returns False if the caller does not own it."""
    deleted = db.execute(
        "DELETE FROM api_tokens WHERE id = ? AND user = ?", (token_id, caller.user)
    ).rowcount
    db.commit()
    if deleted == 1:
        for cached_token in [t for t, (o, _) in _cache.items() if o.token_id == token_id]:
            _cache.pop(cached_token, None)
    return deleted == 1
