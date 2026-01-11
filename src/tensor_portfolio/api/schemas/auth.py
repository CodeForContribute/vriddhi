"""
Authentication Schema Definitions.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator
import re


class UserCreate(BaseModel):
    """User registration request."""

    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    name: Optional[str] = Field(None, max_length=100)
    phone: Optional[str] = Field(None, max_length=15)

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        """Validate password strength."""
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not re.search(r"[a-z]", v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one digit")
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", v):
            raise ValueError("Password must contain at least one special character")
        return v

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: Optional[str]) -> Optional[str]:
        """Validate Indian phone number."""
        if v is None:
            return v
        # Remove spaces and dashes
        cleaned = re.sub(r"[\s\-]", "", v)
        # Check for valid Indian mobile number
        if not re.match(r"^(\+91)?[6-9]\d{9}$", cleaned):
            raise ValueError("Invalid Indian mobile number")
        return cleaned


class UserLogin(BaseModel):
    """User login request."""

    email: EmailStr
    password: str


class UserResponse(BaseModel):
    """User information response."""

    id: str
    email: str
    name: Optional[str] = None
    phone: Optional[str] = None
    is_active: bool
    is_verified: bool
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    """JWT token response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(..., description="Access token expiry in seconds")
    refresh_expires_in: int = Field(..., description="Refresh token expiry in seconds")


class TokenRefresh(BaseModel):
    """Token refresh request."""

    refresh_token: str


class PasswordReset(BaseModel):
    """Password reset request."""

    email: EmailStr


class PasswordResetConfirm(BaseModel):
    """Password reset confirmation."""

    token: str
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        """Validate password strength."""
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not re.search(r"[a-z]", v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one digit")
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", v):
            raise ValueError("Password must contain at least one special character")
        return v


class BrokerConnectRequest(BaseModel):
    """Broker OAuth connection request."""

    broker_type: str = Field(..., pattern="^(zerodha|upstox|groww)$")
    redirect_uri: str


class BrokerConnectResponse(BaseModel):
    """Broker OAuth connection response."""

    auth_url: str
    state: str


class BrokerCallbackRequest(BaseModel):
    """Broker OAuth callback request."""

    broker_type: str = Field(..., pattern="^(zerodha|upstox|groww)$")
    auth_code: str
    state: str
    redirect_uri: str


class BrokerConnectionResponse(BaseModel):
    """Broker connection status response."""

    broker_type: str
    is_connected: bool
    broker_user_id: Optional[str] = None
    broker_user_name: Optional[str] = None
    connected_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
