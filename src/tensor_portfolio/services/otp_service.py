"""
OTP Service.

Handles OTP generation, storage, and verification.
Uses Redis for production storage, with in-memory fallback for development.
"""

import secrets
from datetime import datetime, timedelta
from typing import Optional

import structlog

from tensor_portfolio.config import get_settings

logger = structlog.get_logger(__name__)

# In-memory OTP storage fallback (for development)
_otp_store: dict[str, dict] = {}


class OTPService:
    """Service for generating and verifying OTPs."""

    def __init__(self, redis_client=None):
        """
        Initialize OTP service.

        Args:
            redis_client: Optional Redis client. If None, uses in-memory storage.
        """
        self.redis = redis_client
        self.settings = get_settings()
        self.default_ttl = 300  # 5 minutes

    async def generate_otp(
        self,
        identifier: str,
        purpose: str,
        ttl_seconds: int = 300,
    ) -> str:
        """
        Generate and store a new OTP.

        Args:
            identifier: User identifier (email, phone, user_id)
            purpose: Purpose of OTP (email_verify, phone_verify, login_2fa)
            ttl_seconds: Time-to-live in seconds (default 5 minutes)

        Returns:
            Generated 6-digit OTP
        """
        otp = f"{secrets.randbelow(1000000):06d}"
        key = f"otp:{purpose}:{identifier}"
        expires_at = datetime.utcnow() + timedelta(seconds=ttl_seconds)

        if self.redis:
            # Store in Redis with TTL
            await self.redis.setex(
                key,
                ttl_seconds,
                f"{otp}|{expires_at.isoformat()}",
            )
        else:
            # In-memory fallback for development
            _otp_store[key] = {
                "otp": otp,
                "expires_at": expires_at,
            }

        logger.info(
            "otp_generated",
            identifier=identifier[:5] + "...",
            purpose=purpose,
            ttl_seconds=ttl_seconds,
        )

        return otp

    async def verify_otp(
        self,
        identifier: str,
        purpose: str,
        code: str,
    ) -> tuple[bool, Optional[str]]:
        """
        Verify an OTP.

        Args:
            identifier: User identifier
            purpose: Purpose of OTP
            code: OTP code to verify

        Returns:
            Tuple of (is_valid, error_message)
        """
        key = f"otp:{purpose}:{identifier}"

        if self.redis:
            stored_data = await self.redis.get(key)
            if not stored_data:
                return False, "No OTP found. Please request a new one."

            stored_otp, expires_str = stored_data.split("|")
            expires_at = datetime.fromisoformat(expires_str)
        else:
            stored = _otp_store.get(key)
            if not stored:
                return False, "No OTP found. Please request a new one."

            stored_otp = stored["otp"]
            expires_at = stored["expires_at"]

        # Check expiration
        if expires_at < datetime.utcnow():
            await self.delete_otp(identifier, purpose)
            return False, "OTP has expired. Please request a new one."

        # Check OTP match
        if stored_otp != code:
            logger.warning(
                "otp_verification_failed",
                identifier=identifier[:5] + "...",
                purpose=purpose,
            )
            return False, "Invalid OTP. Please try again."

        # OTP verified - delete it
        await self.delete_otp(identifier, purpose)

        logger.info(
            "otp_verified",
            identifier=identifier[:5] + "...",
            purpose=purpose,
        )

        return True, None

    async def delete_otp(self, identifier: str, purpose: str):
        """Delete an OTP."""
        key = f"otp:{purpose}:{identifier}"

        if self.redis:
            await self.redis.delete(key)
        elif key in _otp_store:
            del _otp_store[key]

    async def get_remaining_ttl(
        self,
        identifier: str,
        purpose: str,
    ) -> int:
        """
        Get remaining TTL for an OTP in seconds.

        Returns:
            Remaining seconds, or 0 if expired/not found
        """
        key = f"otp:{purpose}:{identifier}"

        if self.redis:
            ttl = await self.redis.ttl(key)
            return max(0, ttl)
        else:
            stored = _otp_store.get(key)
            if not stored:
                return 0
            remaining = (stored["expires_at"] - datetime.utcnow()).total_seconds()
            return max(0, int(remaining))


# Singleton instance
_otp_service: Optional[OTPService] = None


def get_otp_service(redis_client=None) -> OTPService:
    """Get or create OTP service instance."""
    global _otp_service
    if _otp_service is None:
        _otp_service = OTPService(redis_client)
    return _otp_service
