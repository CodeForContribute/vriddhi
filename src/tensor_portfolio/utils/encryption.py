"""
Encryption utilities for sensitive data.

Uses AES-256 encryption via Fernet for encrypting sensitive fields
like PAN numbers, phone numbers, and broker tokens.
"""

import base64
import hashlib
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken


def _derive_key(secret_key: str) -> bytes:
    """
    Derive a valid Fernet key from a secret string.

    Fernet requires a 32-byte URL-safe base64-encoded key.
    We derive this from the provided secret using SHA256.

    Args:
        secret_key: The secret key string from config

    Returns:
        A valid Fernet key (32 bytes, base64-encoded)
    """
    # Use SHA256 to derive a consistent 32-byte key
    key_bytes = hashlib.sha256(secret_key.encode()).digest()
    return base64.urlsafe_b64encode(key_bytes)


def encrypt_value(plaintext: str, secret_key: str) -> str:
    """
    Encrypt a string value using AES-256 (Fernet).

    Args:
        plaintext: The string to encrypt
        secret_key: The encryption key

    Returns:
        Base64-encoded encrypted string
    """
    if not plaintext:
        return ""

    key = _derive_key(secret_key)
    fernet = Fernet(key)
    encrypted = fernet.encrypt(plaintext.encode())
    return encrypted.decode()


def decrypt_value(ciphertext: str, secret_key: str) -> Optional[str]:
    """
    Decrypt an encrypted string value.

    Args:
        ciphertext: The base64-encoded encrypted string
        secret_key: The encryption key (must match encryption key)

    Returns:
        Decrypted plaintext string, or None if decryption fails

    Raises:
        InvalidToken: If the ciphertext is invalid or the key is wrong
    """
    if not ciphertext:
        return None

    try:
        key = _derive_key(secret_key)
        fernet = Fernet(key)
        decrypted = fernet.decrypt(ciphertext.encode())
        return decrypted.decode()
    except InvalidToken:
        raise ValueError("Invalid encryption key or corrupted ciphertext")


def mask_pan(pan: str) -> str:
    """
    Mask a PAN number for display.

    Shows first 2 and last 2 characters, masks middle.
    Example: ABCDE1234F -> AB****34F

    Args:
        pan: The PAN number

    Returns:
        Masked PAN string
    """
    if not pan or len(pan) < 6:
        return "****"
    return f"{pan[:2]}****{pan[-2:]}"


def mask_phone(phone: str) -> str:
    """
    Mask a phone number for display.

    Shows last 4 digits only.
    Example: 9876543210 -> ******3210

    Args:
        phone: The phone number

    Returns:
        Masked phone string
    """
    if not phone or len(phone) < 4:
        return "****"
    return f"******{phone[-4:]}"
