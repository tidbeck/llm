"""A small HTTP server that lets support staff download exported llm logs."""

import hmac
import os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

EXPORT_DIR = os.environ.get("LLM_EXPORT_DIR", "/var/lib/llm/exports")


def get_export_token() -> "str | None":
    """Return the configured API token, or None when none is set (deny all).

    ``LLM_EXPORT_TOKEN_FILE`` (mode 0600 or stricter, else it is ignored and all requests are denied) takes
    precedence over ``LLM_EXPORT_TOKEN``. It is read on every request, so
    rotating the token means replacing the file, with no restart. Any read
    error means no token, which denies all requests.
    """
    token_file = os.environ.get("LLM_EXPORT_TOKEN_FILE")
    if token_file:
        try:
            st = os.stat(token_file)
            # Refuse a token file that group or others can access.
            if st.st_mode & 0o077:
                return None
            return Path(token_file).read_text().strip() or None
        except OSError:
            return None
    return os.environ.get("LLM_EXPORT_TOKEN") or None


def is_authorized(header: "str | None") -> bool:
    """True if ``header`` is ``Bearer <token>`` matching the configured token."""
    token = get_export_token()
    if not token or not header:
        return False
    scheme, _, supplied = header.partition(" ")
    if scheme != "Bearer" or not supplied:
        return False
    return hmac.compare_digest(supplied.encode(), token.encode())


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
    # Do not advertise the server software or Python version in the Server header.
    server_version = "export"
    sys_version = ""

    def do_GET(self) -> None:
        if not is_authorized(self.headers.get("Authorization")):
            self.send_response(401)
            self.send_header("WWW-Authenticate", "Bearer")
            self.end_headers()
            return
        query = parse_qs(urlparse(self.path).query)
        name = query.get("file", [""])[0]
        path = resolve_export_path(name)
        if path is None:
            self.send_error(404)
            return
        try:
            with open(path, "rb") as handle:
                data = handle.read()
        except OSError:
            # File vanished or is unreadable: generic response, no details.
            self.send_error(404)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(data)


def serve(port: int = 8766) -> None:
    if not get_export_token():
        raise RuntimeError("LLM_EXPORT_TOKEN or LLM_EXPORT_TOKEN_FILE must be set to start the export server")
    HTTPServer(("127.0.0.1", port), ExportHandler).serve_forever()
