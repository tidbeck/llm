"""Small text helpers for the CLI's log output."""


def truncate(text: str, width: int = 80, marker: str = "...") -> str:
    """Shorten ``text`` to at most ``width`` characters, ending with ``marker`` when it was cut."""
    if width <= len(marker):
        raise ValueError("width must be longer than the marker")
    if len(text) <= width:
        return text
    return text[: width - len(marker)] + marker


def count_words(text: str) -> int:
    return len(text.split())
