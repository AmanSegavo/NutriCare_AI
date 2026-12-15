"""Username validation and password hashing for local app accounts."""

import hashlib
import hmac
import re
import secrets


_USERNAME_PATTERN = re.compile(r"[a-z0-9._-]{3,32}\Z")
_PASSWORD_SCHEME = "pbkdf2_sha256"
_PASSWORD_ITERATIONS = 600_000
_MIN_PASSWORD_LENGTH = 8
_MAX_PASSWORD_LENGTH = 128


def normalize_username(username: str) -> str:
    normalized = username.strip().lower()
    if not _USERNAME_PATTERN.fullmatch(normalized):
        raise ValueError(
            "Username harus 3–32 karakter: huruf, angka, titik, garis bawah, "
            "atau tanda hubung."
        )
    return normalized


def validate_password(password: str) -> None:
    if not _MIN_PASSWORD_LENGTH <= len(password) <= _MAX_PASSWORD_LENGTH:
        raise ValueError("Password harus berisi 8–128 karakter.")


def hash_password(password: str) -> str:
    validate_password(password)
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        _PASSWORD_ITERATIONS,
    )
    return (
        f"{_PASSWORD_SCHEME}${_PASSWORD_ITERATIONS}"
        f"${salt.hex()}${digest.hex()}"
    )


def verify_password(password: str, encoded_hash: str) -> bool:
    try:
        scheme, iterations_text, salt_hex, expected_hex = encoded_hash.split("$")
        iterations = int(iterations_text)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(expected_hex)
    except (AttributeError, TypeError, ValueError):
        return False

    if (
        scheme != _PASSWORD_SCHEME
        or not 100_000 <= iterations <= 1_000_000
        or len(salt) != 16
        or len(expected) != 32
        or len(password) > _MAX_PASSWORD_LENGTH
    ):
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(actual, expected)
