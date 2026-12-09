"""Fetch a model card from a URL a user gives, and return its text.

Every request must carry ``Authorization: Bearer <token>`` where the token matches the
``LLM_MODEL_CARD_FETCH_TOKEN`` environment variable. If that variable is not set, all requests are refused.
The server listens on 127.0.0.1 by default.
"""

import hmac
import ipaddress
import json
import os
import socket
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse


MAX_RESPONSE_BYTES = 1024 * 1024  # 1 MB
TOKEN_ENV_VAR = "LLM_MODEL_CARD_FETCH_TOKEN"


class ForbiddenURL(ValueError):
    pass


class ResponseTooLarge(ValueError):
    pass


def _read_limited(response, limit: int = MAX_RESPONSE_BYTES) -> bytes:
    """Read the body, raising ResponseTooLarge once it exceeds limit bytes.

    Enforced on bytes actually read, never on the Content-Length header.
    """
    data = response.read(limit + 1)
    if len(data) > limit:
        raise ResponseTooLarge("Response is too large")
    return data


def _ip_forbidden(address: str) -> bool:
    ip = ipaddress.ip_address(address.split("%", 1)[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    # is_global is False for loopback, private, link-local (including the
    # 169.254.169.254 metadata address), reserved, multicast and unspecified
    return not ip.is_global or ip.is_multicast


def validate_url(url: str) -> None:
    """Raise ForbiddenURL unless url is http(s) to a public address."""
    try:
        parsed = urlparse(url)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        raise ForbiddenURL("Invalid URL")
    if parsed.scheme.lower() not in ("http", "https"):
        raise ForbiddenURL("Only http and https URLs are allowed")
    if parsed.username is not None or parsed.password is not None:
        raise ForbiddenURL("URLs with credentials are not allowed")
    if not hostname:
        raise ForbiddenURL("URL has no host")
    try:
        addresses = socket.getaddrinfo(hostname, port, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError):
        raise ForbiddenURL("Host could not be resolved")
    if not addresses:
        raise ForbiddenURL("Host could not be resolved")
    for info in addresses:
        if _ip_forbidden(info[4][0]):
            raise ForbiddenURL("URL points to a forbidden address")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _open(url: str):
    validate_url(url)
    # Only http(s) handlers: no file:, ftp: or data: support, and no redirects
    opener = urllib.request.OpenerDirector()
    opener.add_handler(urllib.request.HTTPHandler())
    opener.add_handler(urllib.request.HTTPSHandler())
    opener.add_handler(_NoRedirect())
    opener.add_handler(urllib.request.HTTPDefaultErrorHandler())
    opener.add_handler(urllib.request.HTTPErrorProcessor())
    return opener.open(url, timeout=10)


class ModelCardHandler(BaseHTTPRequestHandler):
    def _authorized(self) -> bool:
        expected = os.environ.get(TOKEN_ENV_VAR, "")
        if not expected:
            return False
        header = self.headers.get("Authorization", "")
        scheme, _, supplied = header.partition(" ")
        if scheme.lower() != "bearer":
            return False
        return hmac.compare_digest(supplied.strip().encode(), expected.encode())

    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        if status == 401:
            self.send_header("WWW-Authenticate", "Bearer")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if not self._authorized():
            self._send(401, {"error": "unauthorized"})
            return
        url = parse_qs(urlparse(self.path).query).get("url", [""])[0]
        try:
            with _open(url) as response:
                text = _read_limited(response).decode("utf-8", errors="replace")
        except ForbiddenURL as ex:
            self._send(400, {"error": str(ex)})
            return
        except ResponseTooLarge as ex:
            self._send(413, {"error": str(ex)})
            return
        except Exception:
            # Includes URLError, OSError and http.client errors. Never echo
            # exception text: it can hold hostnames, paths or upstream details.
            self._send(502, {"error": "Could not fetch the URL"})
            return
        self._send(200, {"url": url, "card": text})


def serve(port: int = 8097, host: str = "127.0.0.1") -> None:
    HTTPServer((host, port), ModelCardHandler).serve_forever()
