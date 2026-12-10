import os

import pytest

from llm import template_server


@pytest.fixture
def root(tmp_path, monkeypatch):
    templates = tmp_path / "templates"
    templates.mkdir()
    (templates / "welcome.txt").write_text("hi")
    (tmp_path / "secret.txt").write_text("secret")
    os.symlink(tmp_path / "secret.txt", templates / "link")
    monkeypatch.setattr(template_server, "TEMPLATE_ROOT", str(templates))
    return templates


def test_valid_name(root):
    assert template_server.resolve_template_path("welcome.txt") == str(
        (root / "welcome.txt").resolve()
    )


@pytest.mark.parametrize(
    "name",
    [
        "../secret.txt",
        "../../etc/passwd",
        "/etc/passwd",
        "..\\..\\secret.txt",
        "././../secret.txt",
        "link",
        "",
        "missing.txt",
        "a\x00b",
        "sub/welcome.txt",
        "welcome.txt\n",
        "wel come.txt",
        "..",
        "a..b",
        ".hidden",
        "a" * 200,
    ],
)
def test_rejected(root, name):
    assert template_server.resolve_template_path(name) is None
