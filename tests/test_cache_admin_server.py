import threading
import urllib.error
import urllib.request
from http.server import HTTPServer

import pytest

from llm import cache_admin_server


@pytest.fixture
def server(tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / "a").write_text("x")
    monkeypatch.setattr(cache_admin_server, "CACHE_DIR", str(cache))
    monkeypatch.setenv("LLM_CACHE_ADMIN_TOKEN", "secret")
    httpd = HTTPServer(("127.0.0.1", 0), cache_admin_server.CacheAdminHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}", cache
    httpd.shutdown()
    httpd.server_close()


def _request(url, method, token=None):
    req = urllib.request.Request(url, method=method)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status
    except urllib.error.HTTPError as e:
        return e.code


@pytest.mark.parametrize("token", [None, "wrong"])
def test_unauthenticated_rejected(server, token):
    url, cache = server
    assert _request(url, "GET", token) == 401
    assert _request(url, "DELETE", token) == 401
    assert (cache / "a").exists()


def test_rejected_when_token_not_configured(server, monkeypatch):
    url, cache = server
    monkeypatch.delenv("LLM_CACHE_ADMIN_TOKEN")
    assert _request(url, "DELETE", "") == 401
    assert (cache / "a").exists()


def test_authorized(server):
    url, cache = server
    assert _request(url, "GET", "secret") == 200
    assert _request(url, "DELETE", "secret") == 200
    assert not (cache / "a").exists()


def test_list_excludes_hidden_symlinks_and_directories(server):
    import json

    url, cache = server
    (cache / ".secret").write_text("x")
    (cache / "subdir").mkdir()
    (cache / "link").symlink_to("/etc/hostname")
    (cache / "cache_item1.txt").write_text("x")
    req = urllib.request.Request(url, method="GET")
    req.add_header("Authorization", "Bearer secret")
    with urllib.request.urlopen(req) as resp:
        assert json.load(resp) == {"entries": ["a", "cache_item1.txt"]}
