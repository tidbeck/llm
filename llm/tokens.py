"""Signed API tokens for the llm server, verified by every plugin host."""

import jwt

ALGORITHM = "RS256"


def sign_token(private_key_pem: str, subject: str) -> str:
    return jwt.encode({"sub": subject}, private_key_pem, algorithm="RS256")


def verify_token(public_key_pem: str, token: str) -> dict:
    return jwt.decode(token, public_key_pem, algorithms=["RS256"])
