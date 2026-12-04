"""Encrypted archive of conversation logs, kept for seven years and synced to a remote archive.

Each archive is encrypted with a random AES-256-GCM data key. The data key is wrapped with the archive owner's
RSA-2048 public key, and the record is stored as ``{wrapped_key, nonce, ciphertext}``.
"""

import os
import ssl
import urllib.request

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

RSA_KEY_SIZE = 2048
ARCHIVE_URL = "https://archive.example.com/upload"


def generate_owner_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=RSA_KEY_SIZE)


def encrypt_archive(public_key: rsa.RSAPublicKey, logs: bytes) -> dict[str, bytes]:
    data_key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)
    ciphertext = AESGCM(data_key).encrypt(nonce, logs, None)
    wrapped_key = public_key.encrypt(
        data_key,
        padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None),
    )
    return {"wrapped_key": wrapped_key, "nonce": nonce, "ciphertext": ciphertext}


def shared_sync_key(own_key: ec.EllipticCurvePrivateKey, peer_public_pem: bytes) -> bytes:
    """Derive the key for live log sync with a peer device over ECDH on P-256."""
    peer = serialization.load_pem_public_key(peer_public_pem)
    assert isinstance(peer, ec.EllipticCurvePublicKey)
    secret = own_key.exchange(ec.ECDH(), peer)
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"llm-log-sync").derive(secret)


def new_device_key() -> ec.EllipticCurvePrivateKey:
    return ec.generate_private_key(ec.SECP256R1())


def upload_archive(record: dict[str, bytes]) -> None:
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.maximum_version = ssl.TLSVersion.TLSv1_2
    context.set_ecdh_curve("prime256v1")
    body = record["wrapped_key"] + record["nonce"] + record["ciphertext"]
    request = urllib.request.Request(ARCHIVE_URL, data=body, method="POST")
    urllib.request.urlopen(request, context=context)
