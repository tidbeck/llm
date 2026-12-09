"""Export a conversation log to a compressed archive on request."""

import contextlib
import os
import re
import subprocess
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

# Only letters, digits, underscores and dashes: no path separators, dots or shell metacharacters.
VALID_NAME = re.compile(r"[A-Za-z0-9_-]{1,64}")


class ExportHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        name = parse_qs(urlparse(self.path).query).get("name", ["logs"])[0]
        if not VALID_NAME.fullmatch(name):
            self.send_error(400)
            return
        path = f"/tmp/{name}.tar.gz"
        # Remove any earlier file so its mode (or a planted symlink) is never reused.
        with contextlib.suppress(FileNotFoundError):
            os.unlink(path)
        # O_EXCL | O_NOFOLLOW create the file fresh with mode 0600 whatever the umask allows.
        fd = os.open(
            path,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
        try:
            # Argument list, no shell: ``name`` is never interpreted by a shell.
            subprocess.run(["tar", "-czf", "-", "logs/"], stdout=fd, check=True)
        finally:
            os.close(fd)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"exported")


def serve(port: int = 8096) -> None:
    HTTPServer(("127.0.0.1", port), ExportHandler).serve_forever()
