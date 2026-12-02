"""Load and save prompt templates by name for the `llm templates` commands and the local web UI."""

from pathlib import Path

from llm import user_dir


def templates_dir() -> Path:
    path = user_dir() / "templates"
    path.mkdir(parents=True, exist_ok=True)
    return path


def load_template(name: str) -> str:
    """Return the text of the template called ``name``."""
    return (templates_dir() / f"{name}.yaml").read_text()


def save_template(name: str, text: str) -> Path:
    """Save ``text`` as the template called ``name`` and return its path."""
    path = templates_dir() / f"{name}.yaml"
    path.write_text(text)
    return path
