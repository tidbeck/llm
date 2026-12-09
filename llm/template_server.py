"""Serve saved prompt templates over HTTP."""

import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Optional
from urllib.parse import parse_qs, urlparse

TEMPLATE_ROOT = os.path.join(os.path.dirname(__file__), "templates")


def resolve_template_path(name: str) -> Optional[str]:
    """Return the real path of a template inside TEMPLATE_ROOT, or None."""
    if not name or "\x00" in name or "\\" in name or os.path.isabs(name):
        return None
    root = os.path.realpath(TEMPLATE_ROOT)
    path = os.path.realpath(os.path.join(root, name))
    if os.path.commonpath([root, path]) != root or not os.path.isfile(path):
        return None
    return path


class TemplateHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        query = parse_qs(urlparse(self.path).query)
        name = query.get("name", [""])[0]
        path = resolve_template_path(name)
        if path is None:
            self.send_error(404, "Template not found")
            return
        try:
            with open(path, "rb") as f:
                body = f.read()
        except OSError:
            self.send_error(404, "Template not found")
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(body)


def serve(port: int = 8099) -> None:
    HTTPServer(("0.0.0.0", port), TemplateHandler).serve_forever()
