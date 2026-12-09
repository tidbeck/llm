"""An HTTP endpoint to manage the response cache."""

import json
import os
import shutil
from http.server import BaseHTTPRequestHandler, HTTPServer

CACHE_DIR = os.path.join(os.path.dirname(__file__), "cache")


class CacheAdminHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        entries = sorted(os.listdir(CACHE_DIR)) if os.path.isdir(CACHE_DIR) else []
        self._send(200, {"entries": entries})

    def do_DELETE(self) -> None:
        shutil.rmtree(CACHE_DIR, ignore_errors=True)
        os.makedirs(CACHE_DIR, exist_ok=True)
        self._send(200, {"cleared": True})

    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)


def serve(port: int = 8098) -> None:
    HTTPServer(("0.0.0.0", port), CacheAdminHandler).serve_forever()
