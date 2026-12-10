"""Serve saved prompt templates over HTTP."""

import os
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Optional
from urllib.parse import parse_qs, urlparse

TEMPLATE_ROOT = os.path.join(os.path.dirname(__file__), "templates")


VALID_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}")


def is_valid_name(name: str) -> bool:
    """Allow only letters, digits, underscore, hyphen and dot, with no '..'."""
    return VALID_NAME.fullmatch(name) is not None and ".." not in name


def resolve_template_path(name: str) -> Optional[str]:
    """Return the real path of a template inside TEMPLATE_ROOT, or None."""
    if not is_valid_name(name):
        return None
    root = os.path.realpath(TEMPLATE_ROOT)
    path = os.path.realpath(os.path.join(root, name))
    if os.path.commonpath([root, path]) != root or not os.path.isfile(path):
        return None
    return path


class TemplateHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        try:
            self._serve_template()
        except Exception:
            # Never leak a stack trace, a path or system details to the caller.
            self.send_error(500, "Internal server error")

    def log_error(self, format: str, *args: object) -> None:
        # Errors are logged without the request's path, which may name files.
        super().log_error("%s", "template request failed")

    def _serve_template(self) -> None:
        query = parse_qs(urlparse(self.path).query)
        name = query.get("name", [""])[0]
        if not is_valid_name(name):
            self.send_error(400, "Invalid template name")
            return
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
