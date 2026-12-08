"""A small HTTP server that lets support staff download exported llm logs."""

import os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

EXPORT_DIR = os.environ.get("LLM_EXPORT_DIR", "/var/lib/llm/exports")


def resolve_export_path(name: str) -> "Path | None":
    """Return the file for ``name`` if it is inside EXPORT_DIR, else None."""
    if not name or "\x00" in name or Path(name).is_absolute():
        return None
    root = Path(EXPORT_DIR).resolve()
    path = (root / name).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        return None
    return path


class ExportHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        query = parse_qs(urlparse(self.path).query)
        name = query.get("file", [""])[0]
        path = resolve_export_path(name)
        if path is None:
            self.send_error(404)
            return
        with open(path, "rb") as handle:
            data = handle.read()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(data)


def serve(port: int = 8766) -> None:
    HTTPServer(("127.0.0.1", port), ExportHandler).serve_forever()
