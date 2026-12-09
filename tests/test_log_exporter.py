import pytest

from llm import log_exporter


@pytest.fixture
def export_dir(tmp_path, monkeypatch):
    root = tmp_path / "out"
    root.mkdir()
    monkeypatch.setattr(log_exporter, "EXPORT_DIR", str(root))

    def fake_run(cmd, check):
        with open(cmd[2], "w") as f:
            f.write("archive")

    monkeypatch.setattr(log_exporter.subprocess, "run", fake_run)
    return root


def test_export_writes_inside_dir(export_dir):
    path = log_exporter.export_archive("logs")
    assert path == str(export_dir / "logs.tar.gz")
    assert (export_dir / "logs.tar.gz").read_text() == "archive"
    assert [p.name for p in export_dir.iterdir()] == ["logs.tar.gz"]


@pytest.mark.parametrize("name", ["../x", "/etc/x", "a/b", "..%2fx", "", "a.b"])
def test_export_rejects_bad_names(export_dir, name):
    with pytest.raises(ValueError):
        log_exporter.export_archive(name)


def test_export_does_not_follow_symlink(export_dir, tmp_path):
    victim = tmp_path / "victim.txt"
    victim.write_text("keep")
    (export_dir / "logs.tar.gz").symlink_to(victim)
    log_exporter.export_archive("logs")
    assert victim.read_text() == "keep"
    assert not (export_dir / "logs.tar.gz").is_symlink()
