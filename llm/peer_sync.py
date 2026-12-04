"""Sync conversation history between a user's devices through the relay server.

Each device has a long-lived P-256 key pair. Two devices agree on a session key with ECDH, and every history batch is
encrypted with AES-256-GCM under that key before it is sent to the relay over TLS. History contains full prompts and
responses, and users keep it for years.
"""

import json
import os
import ssl
import urllib.request

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

RELAY_URL = "https://relay.example.com/history"


def device_key() -> ec.EllipticCurvePrivateKey:
    return ec.generate_private_key(ec.SECP256R1())


def session_key(own: ec.EllipticCurvePrivateKey, peer_pem: bytes) -> bytes:
    peer = serialization.load_pem_public_key(peer_pem)
    assert isinstance(peer, ec.EllipticCurvePublicKey)
    shared = own.exchange(ec.ECDH(), peer)
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"history-sync").derive(shared)


def push_history(key: bytes, device_id: str, entries: list[dict]) -> None:
    nonce = os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, json.dumps(entries).encode(), device_id.encode())
    context = ssl.create_default_context()
    context.maximum_version = ssl.TLSVersion.TLSv1_2
    context.set_ecdh_curve("prime256v1")
    body = json.dumps({"device": device_id, "nonce": nonce.hex(), "data": ciphertext.hex()}).encode()
    request = urllib.request.Request(RELAY_URL, data=body, method="POST", headers={"Content-Type": "application/json"})
    urllib.request.urlopen(request, context=context)
