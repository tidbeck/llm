"""A small HTTP server that lets support staff download exported llm logs."""

import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

EXPORT_DIR = os.environ.get("LLM_EXPORT_DIR", "/var/lib/llm/exports")


class ExportHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        query = parse_qs(urlparse(self.path).query)
        name = query.get("file", [""])[0]
        base = os.path.realpath(EXPORT_DIR)
        path = os.path.realpath(os.path.join(base, name))
        if not name or os.path.commonpath([base, path]) != base or path == base:
            self.send_error(400, "Invalid file name")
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
