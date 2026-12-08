"""A small HTTP server that lets support staff download exported llm logs."""

import os
from typing import Optional
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

EXPORT_DIR = os.environ.get("LLM_EXPORT_DIR", "/var/lib/llm/exports")


def resolve_export_path(name: str) -> Optional[str]:
    """Return the real path of ``name`` inside EXPORT_DIR, or None if it escapes."""
    if not name or "\x00" in name or os.path.isabs(name):
        return None
    base = os.path.realpath(EXPORT_DIR)
    path = os.path.realpath(os.path.join(base, name))
    if os.path.commonpath([base, path]) != base or path == base:
        return None
    if not os.path.isfile(path):
        return None
    return path


class ExportHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        query = parse_qs(urlparse(self.path).query)
        name = query.get("file", [""])[0]
        path = resolve_export_path(name)
        if path is None:
            self.send_error(404, "Not found")
            return
        try:
            with open(path, "rb") as handle:
                data = handle.read()
        except OSError:
            self.send_error(404, "Not found")
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(data)


def serve(port: int = 8766) -> None:
    HTTPServer(("127.0.0.1", port), ExportHandler).serve_forever()
