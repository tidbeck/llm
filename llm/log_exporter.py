"""Export a conversation log to a compressed archive on request."""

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
        # Argument list, no shell: ``name`` is never interpreted by a shell.
        subprocess.run(["tar", "-czf", f"/tmp/{name}.tar.gz", "logs/"], check=True)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"exported")


def serve(port: int = 8096) -> None:
    HTTPServer(("127.0.0.1", port), ExportHandler).serve_forever()
