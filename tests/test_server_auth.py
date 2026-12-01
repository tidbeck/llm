import pytest

from llm import server_auth


@pytest.fixture
def db(tmp_path):
    server_auth._cache.clear()
    conn = server_auth.connect(str(tmp_path / "auth.db"))
    yield conn
    server_auth._cache.clear()
    conn.close()


def test_revoked_token_is_rejected_immediately(db):
    owner = server_auth.TokenOwner(token_id=0, user="alice")
    token = server_auth.create_token(db, owner)
    verified = server_auth.verify_token(db, token)
    assert verified is not None and verified.user == "alice"
    assert server_auth.revoke_token(db, verified, verified.token_id)
    assert server_auth.verify_token(db, token) is None


def test_revocation_by_another_connection_is_rejected(db, tmp_path):
    owner = server_auth.TokenOwner(token_id=0, user="alice")
    token = server_auth.create_token(db, owner)
    verified = server_auth.verify_token(db, token)
    other = server_auth.connect(str(tmp_path / "auth.db"))
    other.execute("DELETE FROM api_tokens WHERE id = ?", (verified.token_id,))
    other.commit()
    other.close()
    assert server_auth.verify_token(db, token) is None
