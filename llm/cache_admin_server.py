"""An HTTP endpoint to manage the response cache.

Every request must carry ``Authorization: Bearer <token>`` where the token matches the
``LLM_CACHE_ADMIN_TOKEN`` environment variable. If that variable is not set, all requests are refused.
"""

import hmac
import json
import os
import shutil
from http.server import BaseHTTPRequestHandler, HTTPServer

CACHE_DIR = os.path.join(os.path.dirname(__file__), "cache")
TOKEN_ENV_VAR = "LLM_CACHE_ADMIN_TOKEN"


def list_cache_entries() -> list[str]:
    """Names of regular, non-hidden, non-symlink files directly inside CACHE_DIR."""
    if not os.path.isdir(CACHE_DIR):
        return []
    names = []
    with os.scandir(CACHE_DIR) as it:
        for entry in it:
            name = entry.name
            if name.startswith(".") or ".." in name:
                continue
            if "/" in name or "\\" in name or os.path.isabs(name):
                continue
            if entry.is_symlink() or not entry.is_file(follow_symlinks=False):
                continue
            names.append(name)
    return sorted(names)


class CacheAdminHandler(BaseHTTPRequestHandler):
    def _authorized(self) -> bool:
        expected = os.environ.get(TOKEN_ENV_VAR, "")
        if not expected:
            return False
        header = self.headers.get("Authorization", "")
        scheme, _, supplied = header.partition(" ")
        if scheme.lower() != "bearer":
            return False
        return hmac.compare_digest(supplied.strip().encode(), expected.encode())

    def do_GET(self) -> None:
        if not self._authorized():
            self._send(401, {"error": "unauthorized"})
            return
        self._send(200, {"entries": list_cache_entries()})

    def do_DELETE(self) -> None:
        if not self._authorized():
            self._send(401, {"error": "unauthorized"})
            return
        shutil.rmtree(CACHE_DIR, ignore_errors=True)
        os.makedirs(CACHE_DIR, exist_ok=True)
        self._send(200, {"cleared": True})

    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        if status == 401:
            self.send_header("WWW-Authenticate", "Bearer")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def serve(port: int = 8098, host: str = "127.0.0.1") -> None:
    HTTPServer((host, port), CacheAdminHandler).serve_forever()
