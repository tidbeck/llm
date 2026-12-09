"""Fetch a model card from a URL a user gives, and return its text."""

import ipaddress
import json
import socket
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse


MAX_RESPONSE_BYTES = 1024 * 1024  # 1 MB


class ForbiddenURL(ValueError):
    pass


class ResponseTooLarge(ValueError):
    pass


def _read_limited(response, limit: int = MAX_RESPONSE_BYTES) -> bytes:
    """Read the body, raising ResponseTooLarge as soon as it exceeds limit bytes."""
    declared = response.headers.get("Content-Length")
    if declared is not None:
        try:
            if int(declared) > limit:
                raise ResponseTooLarge("Response is too large")
        except ValueError:
            pass  # malformed header: rely on the byte cap below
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
    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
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
        except (urllib.error.URLError, OSError):
            self._send(502, {"error": "Could not fetch the URL"})
            return
        self._send(200, {"url": url, "card": text})


def serve(port: int = 8097) -> None:
    HTTPServer(("0.0.0.0", port), ModelCardHandler).serve_forever()
