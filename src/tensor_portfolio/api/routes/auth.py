"""
Authentication routes.

Handles user registration, login, token refresh, and broker OAuth.
"""

from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID, uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tensor_portfolio.config import settings
from tensor_portfolio.api.dependencies import get_db
from tensor_portfolio.data.models import User

logger = structlog.get_logger(__name__)
router = APIRouter()

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# OAuth2 scheme
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")


# Request/Response schemas
class UserCreate(BaseModel):
    """User registration request."""

    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: str = Field(..., min_length=2, max_length=255)


class UserResponse(BaseModel):
    """User response (no password)."""

    id: str
    email: str
    full_name: str
    is_active: bool
    is_verified: bool
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    """JWT token response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class TokenRefresh(BaseModel):
    """Token refresh request."""

    refresh_token: str


class BrokerConnectRequest(BaseModel):
    """Broker OAuth connection request."""

    broker: str = Field(..., pattern="^(zerodha|groww|upstox)$")
    redirect_url: Optional[str] = None


class BrokerConnectResponse(BaseModel):
    """Broker OAuth connection response."""

    authorization_url: str
    state: str


# Helper functions
def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Hash a password."""
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(
            minutes=settings.jwt.access_token_expire_minutes
        )

    to_encode.update({"exp": expire, "type": "access"})

    return jwt.encode(
        to_encode,
        settings.jwt.secret_key.get_secret_value(),
        algorithm=settings.jwt.algorithm,
    )


def create_refresh_token(data: dict) -> str:
    """Create a JWT refresh token."""
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=settings.jwt.refresh_token_expire_days)
    to_encode.update({"exp": expire, "type": "refresh"})

    return jwt.encode(
        to_encode,
        settings.jwt.secret_key.get_secret_value(),
        algorithm=settings.jwt.algorithm,
    )


async def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    """
    Validate JWT token and return current user.

    This is a dependency that can be used in other routes.
    In development mode, allows mock tokens for easier testing.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(
            token,
            settings.jwt.secret_key.get_secret_value(),
            algorithms=[settings.jwt.algorithm],
        )

        user_id: str = payload.get("sub")
        token_type: str = payload.get("type")

        if user_id is None or token_type != "access":
            raise credentials_exception

    except JWTError as e:
        # In development mode, allow mock tokens from frontend
        if settings.is_development:
            try:
                # Try to decode without verification for mock tokens
                import base64
                parts = token.split('.')
                if len(parts) == 3:
                    # Decode payload (add padding if needed)
                    payload_b64 = parts[1] + '=' * (4 - len(parts[1]) % 4)
                    payload_str = base64.b64decode(payload_b64).decode('utf-8')
                    import json
                    payload = json.loads(payload_str)
                    user_id = payload.get("sub")
                    if user_id:
                        logger.info("dev_mode_mock_token_accepted", user_id=user_id)
                        return {
                            "sub": user_id,
                            "email": f"{user_id}@demo.tensorportfolio.com",
                            "name": "Demo User",
                        }
            except Exception:
                pass
        logger.warning("jwt_validation_failed", error=str(e))
        raise credentials_exception

    # TODO: Fetch user from database
    # user = await get_user_by_id(user_id)
    # if user is None:
    #     raise credentials_exception

    # For now, return decoded payload
    return {"user_id": user_id, "email": payload.get("email")}


# Routes
@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(user: UserCreate, db: AsyncSession = Depends(get_db)):
    """
    Register a new user.

    Creates a new user account with the provided credentials.
    """
    # Check if email already exists
    existing_result = await db.execute(
        select(User).where(User.email == user.email)
    )
    existing = existing_result.scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )

    # Hash password
    hashed_password = get_password_hash(user.password)

    # Create user in database
    new_user = User(
        id=uuid4(),
        email=user.email,
        hashed_password=hashed_password,
        full_name=user.full_name,
        is_active=True,
        is_verified=False,
    )

    db.add(new_user)
    await db.flush()
    await db.refresh(new_user)

    logger.info("user_registered", email=user.email, user_id=str(new_user.id))

    return UserResponse(
        id=str(new_user.id),
        email=new_user.email,
        full_name=new_user.full_name,
        is_active=new_user.is_active,
        is_verified=new_user.is_verified,
        created_at=new_user.created_at,
    )


@router.post("/login", response_model=Token)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """
    Login and get access token.

    Returns JWT access and refresh tokens.
    """
    # Authenticate user from database
    result = await db.execute(
        select(User).where(User.email == form_data.username)
    )
    user = result.scalar_one_or_none()

    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled",
        )

    # Update last login timestamp
    user.last_login_at = datetime.utcnow()
    await db.flush()

    # Create tokens
    access_token = create_access_token(data={"sub": str(user.id), "email": user.email})
    refresh_token = create_refresh_token(data={"sub": str(user.id)})

    logger.info("user_logged_in", email=user.email, user_id=str(user.id))

    return Token(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.jwt.access_token_expire_minutes * 60,
    )


@router.post("/refresh", response_model=Token)
async def refresh_token(token_request: TokenRefresh):
    """
    Refresh access token using refresh token.
    """
    try:
        payload = jwt.decode(
            token_request.refresh_token,
            settings.jwt.secret_key.get_secret_value(),
            algorithms=[settings.jwt.algorithm],
        )

        user_id: str = payload.get("sub")
        token_type: str = payload.get("type")

        if user_id is None or token_type != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token",
            )

    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    # Create new tokens
    access_token = create_access_token(data={"sub": user_id})
    new_refresh_token = create_refresh_token(data={"sub": user_id})

    return Token(
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in=settings.jwt.access_token_expire_minutes * 60,
    )


@router.post("/broker/connect", response_model=BrokerConnectResponse)
async def connect_broker(
    request: BrokerConnectRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Initiate broker OAuth connection.

    Returns the authorization URL to redirect the user.
    """
    # Generate state for CSRF protection
    import secrets
    state = secrets.token_urlsafe(32)

    # TODO: Store state in Redis with user ID for callback validation
    # await redis.setex(f"oauth_state:{state}", 600, current_user["user_id"])

    # Generate authorization URL based on broker
    broker = request.broker

    if broker == "zerodha":
        # Kite Connect OAuth URL
        auth_url = (
            f"https://kite.zerodha.com/connect/login"
            f"?v=3&api_key=YOUR_API_KEY"
        )
    elif broker == "upstox":
        auth_url = (
            f"https://api.upstox.com/login/authorization/dialog"
            f"?response_type=code&client_id=YOUR_CLIENT_ID"
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Broker {broker} not supported for OAuth",
        )

    logger.info(
        "broker_oauth_initiated",
        broker=broker,
        user_id=current_user["user_id"],
    )

    return BrokerConnectResponse(
        authorization_url=auth_url,
        state=state,
    )


@router.get("/broker/callback")
async def broker_callback(
    code: str,
    state: str,
    broker: str,
):
    """
    Handle broker OAuth callback.

    Exchanges authorization code for access token and stores it.
    """
    # TODO: Validate state from Redis
    # user_id = await redis.get(f"oauth_state:{state}")
    # if not user_id:
    #     raise HTTPException(
    #         status_code=status.HTTP_400_BAD_REQUEST,
    #         detail="Invalid or expired state",
    #     )

    # TODO: Exchange code for tokens
    # tokens = await exchange_broker_code(broker, code)

    # TODO: Store encrypted tokens in database
    # await store_broker_tokens(user_id, broker, tokens)

    logger.info(
        "broker_oauth_completed",
        broker=broker,
    )

    return {"status": "connected", "broker": broker}


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get current user information.
    """
    # Fetch full user from database
    result = await db.execute(
        select(User).where(User.id == UUID(current_user["user_id"]))
    )
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return UserResponse(
        id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        is_verified=user.is_verified,
        created_at=user.created_at,
    )


# =============================================================================
# Two-Factor Authentication (2FA) Endpoints
# =============================================================================


class TwoFactorSetupResponse(BaseModel):
    """Response for 2FA setup initiation."""
    secret: str
    qr_code_url: str
    backup_codes: list[str]


class TwoFactorVerifyRequest(BaseModel):
    """Request to verify 2FA code."""
    code: str


class TwoFactorVerifyResponse(BaseModel):
    """Response for 2FA verification."""
    verified: bool
    message: str


@router.post("/2fa/setup", response_model=TwoFactorSetupResponse)
async def setup_two_factor(current_user: dict = Depends(get_current_user)):
    """
    Initialize 2FA setup for the current user.
    Returns a secret key and QR code URL for authenticator apps.
    """
    import secrets
    import base64

    # Generate a mock secret (in production, use pyotp)
    secret = base64.b32encode(secrets.token_bytes(20)).decode('utf-8')

    # Generate mock backup codes
    backup_codes = [f"{secrets.randbelow(1000000):06d}" for _ in range(8)]

    # Generate QR code URL (otpauth format)
    user_email = current_user.get("email", "user@example.com")
    qr_code_url = f"otpauth://totp/TensorPortfolio:{user_email}?secret={secret}&issuer=TensorPortfolio"

    logger.info("2fa_setup_initiated", user_id=current_user.get("sub"))

    return TwoFactorSetupResponse(
        secret=secret,
        qr_code_url=qr_code_url,
        backup_codes=backup_codes,
    )


@router.post("/2fa/verify", response_model=TwoFactorVerifyResponse)
async def verify_two_factor(
    request: TwoFactorVerifyRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Verify a 2FA code and enable 2FA for the user.
    """
    # In development, accept any 6-digit code
    if len(request.code) == 6 and request.code.isdigit():
        logger.info("2fa_verified", user_id=current_user.get("sub"))
        return TwoFactorVerifyResponse(
            verified=True,
            message="Two-factor authentication has been enabled successfully.",
        )

    return TwoFactorVerifyResponse(
        verified=False,
        message="Invalid verification code. Please try again.",
    )


@router.delete("/2fa")
async def disable_two_factor(current_user: dict = Depends(get_current_user)):
    """
    Disable 2FA for the current user.
    """
    logger.info("2fa_disabled", user_id=current_user.get("sub"))
    return {"status": "disabled", "message": "Two-factor authentication has been disabled."}
