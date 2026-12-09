"""Serve saved prompt templates over HTTP."""

import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

TEMPLATE_ROOT = os.path.join(os.path.dirname(__file__), "templates")


class TemplateHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        query = parse_qs(urlparse(self.path).query)
        name = query.get("name", [""])[0]
        path = os.path.join(TEMPLATE_ROOT, name)
        with open(path, "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(body)


def serve(port: int = 8099) -> None:
    HTTPServer(("0.0.0.0", port), TemplateHandler).serve_forever()
