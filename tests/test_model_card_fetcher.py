import http.client

import pytest

from llm import model_card_fetcher as mcf


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://example.com/x",
        "gopher://example.com",
        "data:text/plain,hello",
        "http://localhost/",
        "http://127.0.0.1/",
        "http://[::1]/",
        "http://10.0.0.1/",
        "http://192.168.1.1/",
        "http://172.16.0.1/",
        "http://172.31.255.255/",
        "http://169.254.169.254/latest/meta-data/",
        "http://2130706433/",
        "http://0x7f000001/",
        "http://user:pass@192.168.1.1/secret",
        "http://[::ffff:127.0.0.1]/",
        "",
    ],
)
def test_forbidden_urls_rejected(url):
    with pytest.raises(mcf.ForbiddenURL):
        mcf.validate_url(url)


def test_hostname_resolving_to_private_ip_rejected(monkeypatch):
    monkeypatch.setattr(
        mcf.socket,
        "getaddrinfo",
        lambda *a, **k: [(2, 1, 6, "", ("127.0.0.1", 80))],
    )
    with pytest.raises(mcf.ForbiddenURL):
        mcf.validate_url("http://internal.example/")


@pytest.mark.parametrize("url", ["http://example.com/a", "https://example.com/b"])
def test_public_http_urls_accepted(monkeypatch, url):
    monkeypatch.setattr(
        mcf.socket,
        "getaddrinfo",
        lambda *a, **k: [(2, 1, 6, "", ("93.184.216.34", 80))],
    )
    mcf.validate_url(url)


class _FakeResponse:
    def __init__(self, body, headers=None):
        import io

        self._io = io.BytesIO(body)
        self.headers = headers or {}

    def read(self, n=-1):
        return self._io.read(n)


def test_response_within_limit_returned():
    assert mcf._read_limited(_FakeResponse(b"hello"), limit=10) == b"hello"


def test_response_over_limit_aborted():
    with pytest.raises(mcf.ResponseTooLarge):
        mcf._read_limited(_FakeResponse(b"x" * 11), limit=10)


def test_response_exactly_at_limit_accepted():
    assert mcf._read_limited(_FakeResponse(b"x" * 10), limit=10) == b"x" * 10


def test_large_declared_content_length_small_body_accepted():
    body = b"x" * 5
    assert mcf._read_limited(_FakeResponse(body, {"Content-Length": "999"}), limit=10) == body


def test_lying_content_length_still_capped():
    with pytest.raises(mcf.ResponseTooLarge):
        mcf._read_limited(_FakeResponse(b"x" * 50, {"Content-Length": "1"}), limit=10)


@pytest.mark.parametrize(
    "exc",
    [OSError("/secret/path"), http.client.BadStatusLine("secret"), RuntimeError("secret")],
)
def test_fetch_failure_returns_generic_502(monkeypatch, exc):
    def boom(url):
        raise exc

    monkeypatch.setattr(mcf, "_open", boom)
    monkeypatch.setenv(mcf.TOKEN_ENV_VAR, "secret-token")
    handler = mcf.ModelCardHandler.__new__(mcf.ModelCardHandler)
    handler.headers = {"Authorization": "Bearer secret-token"}
    handler.path = "/?url=http://example.com/"
    sent = []
    handler._send = lambda status, payload: sent.append((status, payload))
    handler.do_GET()
    assert sent == [(502, {"error": "Could not fetch the URL"})]


@pytest.mark.parametrize(
    "token_env,header",
    [
        (None, None),
        (None, "Bearer anything"),
        ("secret-token", None),
        ("secret-token", "Bearer wrong"),
        ("secret-token", "Basic secret-token"),
    ],
)
def test_unauthorized_requests_rejected_without_fetching(monkeypatch, token_env, header):
    def fail(url):
        raise AssertionError("must not fetch")

    monkeypatch.setattr(mcf, "_open", fail)
    if token_env is None:
        monkeypatch.delenv(mcf.TOKEN_ENV_VAR, raising=False)
    else:
        monkeypatch.setenv(mcf.TOKEN_ENV_VAR, token_env)
    handler = mcf.ModelCardHandler.__new__(mcf.ModelCardHandler)
    handler.headers = {"Authorization": header} if header else {}
    handler.path = "/?url=http://example.com/"
    sent = []
    handler._send = lambda status, payload: sent.append((status, payload))
    handler.do_GET()
    assert sent == [(401, {"error": "unauthorized"})]
