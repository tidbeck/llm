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
