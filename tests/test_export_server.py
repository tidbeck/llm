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
