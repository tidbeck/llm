"""Export a conversation log to a compressed archive on request."""

import os
import re
import subprocess
import tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from llm.export_server import get_export_token, is_authorized

# Only letters, digits, underscores and dashes: no path separators, dots or shell metacharacters.
VALID_NAME = re.compile(r"[A-Za-z0-9_-]{1,64}")
EXPORT_DIR = "/tmp"


def export_archive(name: str) -> str:
    """Write the archive as ``EXPORT_DIR/<name>.tar.gz`` and return its path.

    The archive is written to a freshly created private temporary file and then renamed
    into place. ``os.replace`` replaces a pre-existing symlink at the destination instead
    of following it, so the archive can never be written through a symlink.
    """
    if not VALID_NAME.fullmatch(name):
        raise ValueError("invalid name")
    target = os.path.join(EXPORT_DIR, f"{name}.tar.gz")
    if os.path.dirname(os.path.abspath(target)) != os.path.abspath(EXPORT_DIR):
        raise ValueError("invalid name")
    fd, tmp_path = tempfile.mkstemp(prefix=".export-", suffix=".tmp", dir=EXPORT_DIR)
    os.close(fd)
    try:
        # Argument list, no shell: ``name`` is never interpreted by a shell.
        subprocess.run(["tar", "-czf", tmp_path, "logs/"], check=True)
        os.replace(tmp_path, target)
    except BaseException:
        if os.path.lexists(tmp_path):
            os.unlink(tmp_path)
        raise
    return target


def is_local_host_header(header: "str | None") -> bool:
    """True if the Host header names the loopback address (blocks DNS rebinding)."""
    if not header:
        return False
    host = header.rpartition(":")[0] if ":" in header and not header.endswith("]") else header
    return host in ("127.0.0.1", "localhost")


class ExportHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        if not is_local_host_header(self.headers.get("Host")):
            self.send_error(403)
            return
        if not is_authorized(self.headers.get("Authorization")):
            self.send_response(401)
            self.send_header("WWW-Authenticate", "Bearer")
            self.end_headers()
            return
        name = parse_qs(urlparse(self.path).query).get("name", ["logs"])[0]
        if not VALID_NAME.fullmatch(name):
            self.send_error(400)
            return
        export_archive(name)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"exported")


def serve(port: int = 8096) -> None:
    if not get_export_token():
        raise RuntimeError("LLM_EXPORT_TOKEN or LLM_EXPORT_TOKEN_FILE must be set to start the export server")
    HTTPServer(("127.0.0.1", port), ExportHandler).serve_forever()
