import os

import pytest

from llm import export_server


@pytest.fixture
def export_dir(tmp_path, monkeypatch):
    base = tmp_path / "exports"
    (base / "sub").mkdir(parents=True)
    (base / "report.csv").write_text("ok")
    (base / "sub" / "summary.txt").write_text("ok")
    (tmp_path / "secret.txt").write_text("secret")
    os.symlink(tmp_path / "secret.txt", base / "symlink.txt")
    monkeypatch.setattr(export_server, "EXPORT_DIR", str(base))
    return base


@pytest.mark.parametrize(
    "name",
    [
        "",
        "/etc/passwd",
        "../secret.txt",
        "../../etc/passwd",
        "sub/../../secret.txt",
        "symlink.txt",
        "sub",
        "missing.txt",
        "a\x00b",
    ],
)
def test_rejected(export_dir, name):
    assert export_server.resolve_export_path(name) is None


@pytest.mark.parametrize("name", ["report.csv", "sub/summary.txt"])
def test_allowed(export_dir, name):
    path = export_server.resolve_export_path(name)
    assert path == os.path.realpath(export_dir / name)
