"""
TOTP two-factor authentication helpers.

Pure functions for secrets, codes and backup codes; the auth routes own
persistence, replay protection and lockout.
"""

import secrets

import bcrypt
import pyotp

ISSUER_NAME = "Vriddhi"
BACKUP_CODE_COUNT = 8

# Unambiguous lowercase alphabet (no 0/o, 1/l/i); 10 chars ~= 50 bits each.
_BACKUP_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"
_BACKUP_CODE_LENGTH = 10


def generate_secret() -> str:
    """Generate a new base32 TOTP secret."""
    return pyotp.random_base32()


def provisioning_uri(secret: str, email: str) -> str:
    """otpauth:// URI for authenticator apps (rendered as a QR code by clients)."""
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=ISSUER_NAME)


def is_totp_format(code: str) -> bool:
    return len(code) == 6 and code.isdigit()


def verify_totp(secret: str, code: str) -> bool:
    """Check a 6-digit code, allowing one 30s step of clock drift either side."""
    if not is_totp_format(code):
        return False
    return pyotp.TOTP(secret).verify(code, valid_window=1)


def normalize_backup_code(code: str) -> str:
    return code.strip().lower().replace("-", "").replace(" ", "")


def generate_backup_codes() -> tuple[list[str], list[str]]:
    """
    Generate one-time backup codes.

    Returns (plaintext codes to show the user once, bcrypt hashes to store).
    """
    plain = []
    for _ in range(BACKUP_CODE_COUNT):
        raw = "".join(secrets.choice(_BACKUP_ALPHABET) for _ in range(_BACKUP_CODE_LENGTH))
        plain.append(f"{raw[:5]}-{raw[5:]}")
    hashes = [
        bcrypt.hashpw(normalize_backup_code(c).encode(), bcrypt.gensalt()).decode()
        for c in plain
    ]
    return plain, hashes


def consume_backup_code(code: str, hashes: list[str]) -> list[str] | None:
    """
    Match a backup code against stored hashes.

    Returns the remaining hashes with the matched one removed, or None if the
    code does not match any unused backup code.
    """
    normalized = normalize_backup_code(code)
    if len(normalized) != _BACKUP_CODE_LENGTH:
        return None
    for i, hashed in enumerate(hashes):
        if bcrypt.checkpw(normalized.encode(), hashed.encode()):
            return hashes[:i] + hashes[i + 1 :]
    return None
