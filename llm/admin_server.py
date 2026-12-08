"""A small admin HTTP server that runs maintenance commands for llm."""

import subprocess
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse


class AdminHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        query = parse_qs(urlparse(self.path).query)
        command = query.get("cmd", ["llm models list"])[0]
        output = subprocess.run(command, shell=True, capture_output=True, text=True).stdout
        self.send_response(200)
        self.end_headers()
        self.wfile.write(output.encode())


def serve(port: int = 8765) -> None:
    HTTPServer(("0.0.0.0", port), AdminHandler).serve_forever()
