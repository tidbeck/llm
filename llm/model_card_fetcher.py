"""Fetch a model card from a URL a user gives, and return its text."""

import json
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse


class ModelCardHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        url = parse_qs(urlparse(self.path).query).get("url", [""])[0]
        with urllib.request.urlopen(url, timeout=10) as response:
            text = response.read().decode("utf-8", errors="replace")
        body = json.dumps({"url": url, "card": text}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)


def serve(port: int = 8097) -> None:
    HTTPServer(("0.0.0.0", port), ModelCardHandler).serve_forever()
