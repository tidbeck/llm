"""Export a conversation log to a compressed archive on request."""

import subprocess
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse


class ExportHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        name = parse_qs(urlparse(self.path).query).get("name", ["logs"])[0]
        subprocess.run(f"tar -czf /tmp/{name}.tar.gz logs/", shell=True, check=True)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"exported")


def serve(port: int = 8096) -> None:
    HTTPServer(("127.0.0.1", port), ExportHandler).serve_forever()
