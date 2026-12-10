import threading
import urllib.error
import urllib.request

import pytest

from llm import log_exporter


def _post(monkeypatch, headers):
    monkeypatch.setenv("LLM_EXPORT_TOKEN", "s3cret")
    calls = []
    monkeypatch.setattr(log_exporter, "export_archive", lambda name: calls.append(name))
    server = log_exporter.HTTPServer(("127.0.0.1", 0), log_exporter.ExportHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/?name=logs"
        req = urllib.request.Request(url, method="POST", headers=headers)
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, calls
        except urllib.error.HTTPError as e:
            return e.code, calls
    finally:
        server.shutdown()
        server.server_close()


def test_post_requires_token(monkeypatch):
    assert _post(monkeypatch, {}) == (401, [])
    assert _post(monkeypatch, {"Authorization": "Bearer nope"}) == (401, [])
    assert _post(monkeypatch, {"Authorization": "Bearer s3cret"}) == (200, ["logs"])


def test_post_rejects_foreign_host(monkeypatch):
    headers = {"Authorization": "Bearer s3cret", "Host": "evil.example:8096"}
    assert _post(monkeypatch, headers) == (403, [])


def test_serve_requires_token(monkeypatch):
    monkeypatch.delenv("LLM_EXPORT_TOKEN", raising=False)
    monkeypatch.delenv("LLM_EXPORT_TOKEN_FILE", raising=False)
    with pytest.raises(RuntimeError):
        log_exporter.serve()
