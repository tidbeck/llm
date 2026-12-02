import pytest

from llm import server_auth


@pytest.fixture
def db(tmp_path):
    server_auth._cache.clear()
    connection = server_auth.connect(str(tmp_path / "auth.db"))
    yield connection
    server_auth._cache.clear()
    connection.close()


def test_revoked_token_is_rejected_despite_cache(db):
    caller = server_auth.TokenOwner(token_id=0, user="alice")
    token = server_auth.create_token(db, caller)
    owner = server_auth.verify_token(db, token)
    assert owner is not None and owner.user == "alice"
    # Token is now cached
    assert server_auth.revoke_token(db, caller, owner.token_id) is True
    assert server_auth.verify_token(db, token) is None


def test_revoke_by_other_user_keeps_cache(db):
    alice = server_auth.TokenOwner(token_id=0, user="alice")
    mallory = server_auth.TokenOwner(token_id=0, user="mallory")
    token = server_auth.create_token(db, alice)
    owner = server_auth.verify_token(db, token)
    assert server_auth.revoke_token(db, mallory, owner.token_id) is False
    assert server_auth.verify_token(db, token) is not None
