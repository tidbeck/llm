"""A small admin HTTP server that runs maintenance commands for llm."""

import hmac
import os
import subprocess
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

# The only commands the server runs, by name; the request never supplies a command line.
ALLOWED_COMMANDS: dict[str, list[str]] = {
    "models": ["llm", "models", "list"],
    "plugins": ["llm", "plugins"],
}


class AdminHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        expected = os.environ.get("LLM_ADMIN_TOKEN", "")
        given = self.headers.get("Authorization", "").removeprefix("Bearer ")
        if not expected or not hmac.compare_digest(given, expected):
            self.send_response(401)
            self.end_headers()
            return
        query = parse_qs(urlparse(self.path).query)
        name = query.get("cmd", ["models"])[0]
        command = ALLOWED_COMMANDS.get(name)
        if command is None:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b"Unknown command")
            return
        output = subprocess.run(command, shell=False, capture_output=True, text=True).stdout
        self.send_response(200)
        self.end_headers()
        self.wfile.write(output.encode())


def serve(port: int = 8765) -> None:
    HTTPServer(("0.0.0.0", port), AdminHandler).serve_forever()
