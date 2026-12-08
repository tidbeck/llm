import pytest

from llm import export_server


@pytest.fixture
def export_dir(tmp_path, monkeypatch):
    root = tmp_path / "exports"
    (root / "sub").mkdir(parents=True)
    (root / "report.csv").write_text("ok")
    (root / "sub" / "summary.txt").write_text("sub")
    (tmp_path / "secret.txt").write_text("secret")
    (root / "link.txt").symlink_to(tmp_path / "secret.txt")
    monkeypatch.setattr(export_server, "EXPORT_DIR", str(root))
    return root


@pytest.mark.parametrize("name", ["report.csv", "sub/summary.txt"])
def test_allowed(export_dir, name):
    assert export_server.resolve_export_path(name) == (export_dir / name).resolve()


@pytest.mark.parametrize(
    "name",
    ["", "../secret.txt", "sub/../../secret.txt", "/etc/passwd", "link.txt", "sub", "a\x00b"],
)
def test_rejected(export_dir, name):
    assert export_server.resolve_export_path(name) is None


def test_authorization(monkeypatch):
    monkeypatch.setenv("LLM_EXPORT_TOKEN", "s3cret")
    assert export_server.is_authorized("Bearer s3cret")
    for header in [None, "", "Bearer", "Bearer wrong", "s3cret", "Basic s3cret"]:
        assert not export_server.is_authorized(header)


def test_no_token_configured_denies_all(monkeypatch):
    monkeypatch.delenv("LLM_EXPORT_TOKEN", raising=False)
    assert not export_server.is_authorized("Bearer ")
    assert not export_server.is_authorized("Bearer anything")
    with pytest.raises(RuntimeError):
        export_server.serve()


def _get(export_dir, monkeypatch, headers):
    import threading
    import urllib.error
    import urllib.request

    monkeypatch.setenv("LLM_EXPORT_TOKEN", "s3cret")
    server = export_server.HTTPServer(("127.0.0.1", 0), export_server.ExportHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/?file=report.csv"
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()
    finally:
        server.shutdown()
        server.server_close()


def test_http_requires_token(export_dir, monkeypatch):
    assert _get(export_dir, monkeypatch, {}) [0] == 401
    status, body = _get(export_dir, monkeypatch, {"Authorization": "Bearer nope"})
    assert status == 401 and b"ok" not in body
    assert _get(export_dir, monkeypatch, {"Authorization": "Bearer s3cret"}) == (200, b"ok")


def test_token_file_rotation(tmp_path, monkeypatch):
    token_file = tmp_path / "token"
    token_file.write_text("one\n")
    token_file.chmod(0o600)
    monkeypatch.setenv("LLM_EXPORT_TOKEN_FILE", str(token_file))
    monkeypatch.setenv("LLM_EXPORT_TOKEN", "ignored")
    assert export_server.is_authorized("Bearer one")
    token_file.write_text("two\n")
    assert not export_server.is_authorized("Bearer one")
    assert export_server.is_authorized("Bearer two")
    token_file.unlink()
    assert not export_server.is_authorized("Bearer two")


def test_token_file_must_be_private(tmp_path, monkeypatch):
    token_file = tmp_path / "token"
    token_file.write_text("one\n")
    token_file.chmod(0o644)
    monkeypatch.setenv("LLM_EXPORT_TOKEN_FILE", str(token_file))
    assert not export_server.is_authorized("Bearer one")
    token_file.chmod(0o600)
    assert export_server.is_authorized("Bearer one")


def test_http_filesystem_error_is_generic_404(export_dir, monkeypatch):
    missing = export_dir / "gone.csv"
    monkeypatch.setattr(export_server, "resolve_export_path", lambda name: missing)
    status, body = _get(export_dir, monkeypatch, {"Authorization": "Bearer s3cret"})
    assert status == 404
    assert str(export_dir).encode() not in body
    assert b"Traceback" not in body and b"gone.csv" not in body


def test_server_header_hides_implementation(export_dir):
    handler = export_server.ExportHandler
    assert "Python" not in handler.server_version + handler.sys_version
    assert "BaseHTTP" not in handler.server_version + handler.sys_version
