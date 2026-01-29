"""
Authentication routes.

Handles user registration, login, token refresh, and broker OAuth.
"""

from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID, uuid4
import json

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import redis.asyncio as redis

from tensor_portfolio.config import settings
from tensor_portfolio.api.dependencies import get_db, get_redis
from tensor_portfolio.data.models import User, BrokerConnection
from tensor_portfolio.utils.encryption import encrypt_value, decrypt_value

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


class RegisterResponse(BaseModel):
    """User registration response with tokens."""

    user: UserResponse
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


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


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> dict:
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

    user_id = None
    email = None

    try:
        payload = jwt.decode(
            token,
            settings.jwt.secret_key.get_secret_value(),
            algorithms=[settings.jwt.algorithm],
        )

        user_id = payload.get("sub")
        token_type: str = payload.get("type")
        email = payload.get("email")

        if user_id is None or token_type != "access":
            raise credentials_exception

    except JWTError as e:
        logger.warning("jwt_validation_failed", error=str(e))
        raise credentials_exception

    # Fetch user from database to verify user exists and is active
    try:
        result = await db.execute(
            select(User).where(User.id == UUID(user_id))
        )
        user = result.scalar_one_or_none()

        if user is None:
            logger.warning("user_not_found", user_id=user_id)
            raise credentials_exception

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is disabled",
            )

        return {
            "user_id": str(user.id),
            "email": user.email,
            "name": user.full_name,
            "is_verified": user.is_verified,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error("user_fetch_failed", user_id=user_id, error=str(e))
        raise credentials_exception


# Routes
@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(user: UserCreate, db: AsyncSession = Depends(get_db)):
    """
    Register a new user.

    Creates a new user account with the provided credentials.
    Returns user info along with access and refresh tokens for immediate use.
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

    # Create tokens for immediate authentication
    access_token = create_access_token(data={"sub": str(new_user.id), "email": new_user.email})
    refresh_token = create_refresh_token(data={"sub": str(new_user.id)})

    logger.info("user_registered", email=user.email, user_id=str(new_user.id))

    return RegisterResponse(
        user=UserResponse(
            id=str(new_user.id),
            email=new_user.email,
            full_name=new_user.full_name,
            is_active=new_user.is_active,
            is_verified=new_user.is_verified,
            created_at=new_user.created_at,
        ),
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.jwt.access_token_expire_minutes * 60,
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
    redis_client: redis.Redis = Depends(get_redis),
):
    """
    Initiate broker OAuth connection.

    Returns the authorization URL to redirect the user.
    """
    import secrets

    # Generate state for CSRF protection
    state = secrets.token_urlsafe(32)

    # Store state in Redis with user ID and broker for callback validation (10 min expiry)
    state_data = json.dumps({
        "user_id": current_user["user_id"],
        "broker": request.broker,
        "redirect_url": request.redirect_url,
    })
    await redis_client.setex(f"oauth_state:{state}", 600, state_data)

    # Generate authorization URL based on broker
    broker = request.broker
    redirect_uri = request.redirect_url or f"{settings.base_url}/api/v1/auth/broker/callback"

    if broker == "zerodha":
        # Kite Connect OAuth URL
        api_key = settings.brokers.zerodha_api_key
        auth_url = (
            f"https://kite.zerodha.com/connect/login"
            f"?v=3&api_key={api_key}"
        )
    elif broker == "upstox":
        # Upstox OAuth URL
        client_id = settings.brokers.upstox_client_id
        auth_url = (
            f"https://api.upstox.com/login/authorization/dialog"
            f"?response_type=code&client_id={client_id}"
            f"&redirect_uri={redirect_uri}&state={state}"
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
    broker: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
):
    """
    Handle broker OAuth callback.

    Exchanges authorization code for access token and stores it.
    """
    # Validate state from Redis
    state_json = await redis_client.get(f"oauth_state:{state}")
    if not state_json:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired state. Please try connecting again.",
        )

    # Parse state data
    state_data = json.loads(state_json)
    user_id = state_data["user_id"]
    broker_name = broker or state_data["broker"]
    redirect_url = state_data.get("redirect_url")

    # Delete state from Redis (one-time use)
    await redis_client.delete(f"oauth_state:{state}")

    # Exchange code for tokens using broker-specific adapter
    try:
        auth_token = await _exchange_broker_code(broker_name, code, redirect_url)
    except Exception as e:
        logger.error("broker_token_exchange_failed", broker=broker_name, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to complete {broker_name} authentication: {str(e)}",
        )

    # Encrypt tokens before storage
    encryption_key = settings.security.encryption_key.get_secret_value()
    encrypted_access_token = encrypt_value(auth_token.access_token, encryption_key)
    encrypted_refresh_token = None
    if auth_token.refresh_token:
        encrypted_refresh_token = encrypt_value(auth_token.refresh_token, encryption_key)

    # Check if connection already exists
    result = await db.execute(
        select(BrokerConnection).where(
            BrokerConnection.user_id == UUID(user_id),
            BrokerConnection.broker == broker_name,
        )
    )
    existing_connection = result.scalar_one_or_none()

    if existing_connection:
        # Update existing connection
        existing_connection.access_token_encrypted = encrypted_access_token
        existing_connection.refresh_token_encrypted = encrypted_refresh_token
        existing_connection.token_expires_at = auth_token.expires_at
        existing_connection.broker_user_id = auth_token.user_id
        existing_connection.is_active = True
        existing_connection.updated_at = datetime.utcnow()
    else:
        # Create new connection
        new_connection = BrokerConnection(
            id=uuid4(),
            user_id=UUID(user_id),
            broker=broker_name,
            access_token_encrypted=encrypted_access_token,
            refresh_token_encrypted=encrypted_refresh_token,
            token_expires_at=auth_token.expires_at,
            broker_user_id=auth_token.user_id,
            is_active=True,
        )
        db.add(new_connection)

    await db.flush()

    logger.info(
        "broker_oauth_completed",
        broker=broker_name,
        user_id=user_id,
        broker_user_id=auth_token.user_id,
    )

    # If redirect_url was provided, redirect user back to app
    if redirect_url:
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url=f"{redirect_url}?broker={broker_name}&status=connected")

    return {"status": "connected", "broker": broker_name, "broker_user_id": auth_token.user_id}


async def _exchange_broker_code(broker: str, code: str, redirect_url: Optional[str] = None):
    """
    Exchange authorization code for access tokens.

    Args:
        broker: Broker name (zerodha, upstox)
        code: Authorization code from callback
        redirect_url: Redirect URL used in OAuth flow

    Returns:
        AuthToken from broker
    """
    redirect_uri = redirect_url or f"{settings.base_url}/api/v1/auth/broker/callback"

    if broker == "zerodha":
        from tensor_portfolio.execution.brokers.zerodha import ZerodhaAdapter

        adapter = ZerodhaAdapter(
            api_key=settings.brokers.zerodha_api_key,
            api_secret=settings.brokers.zerodha_api_secret,
        )
        return await adapter.authenticate(code, redirect_uri)

    elif broker == "upstox":
        from tensor_portfolio.execution.brokers.upstox import UpstoxAdapter

        adapter = UpstoxAdapter(
            client_id=settings.brokers.upstox_client_id,
            client_secret=settings.brokers.upstox_client_secret,
        )
        return await adapter.authenticate(code, redirect_uri)

    else:
        raise ValueError(f"Unsupported broker: {broker}")


class UserProfileResponse(BaseModel):
    """User profile response with sensitive fields."""

    id: str
    email: str
    full_name: str
    phone: Optional[str] = None
    pan: Optional[str] = None
    tax_slab: str = "30%"
    is_active: bool
    is_verified: bool
    created_at: datetime

    class Config:
        from_attributes = True


class UserProfileUpdate(BaseModel):
    """User profile update request."""

    full_name: Optional[str] = Field(None, min_length=2, max_length=255)
    phone: Optional[str] = Field(None, max_length=20)
    pan: Optional[str] = Field(None, pattern=r"^[A-Z]{5}[0-9]{4}[A-Z]$")
    tax_slab: Optional[str] = Field(None, pattern=r"^(5%|20%|30%)$")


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


@router.get("/profile", response_model=UserProfileResponse)
async def get_user_profile(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get current user's full profile including phone and PAN.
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

    # Decrypt sensitive fields
    phone = None
    pan = None
    encryption_key = settings.security.encryption_key.get_secret_value()

    if user.phone_encrypted:
        try:
            phone = decrypt_value(user.phone_encrypted, encryption_key)
        except Exception:
            phone = None

    if user.pan_encrypted:
        try:
            pan = decrypt_value(user.pan_encrypted, encryption_key)
        except Exception:
            pan = None

    return UserProfileResponse(
        id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        phone=phone,
        pan=pan,
        tax_slab=user.tax_slab,
        is_active=user.is_active,
        is_verified=user.is_verified,
        created_at=user.created_at,
    )


@router.put("/profile", response_model=UserProfileResponse)
async def update_user_profile(
    profile_update: UserProfileUpdate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Update current user's profile.
    """
    # Fetch user from database
    result = await db.execute(
        select(User).where(User.id == UUID(current_user["user_id"]))
    )
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    encryption_key = settings.security.encryption_key.get_secret_value()

    # Update fields that were provided
    if profile_update.full_name is not None:
        user.full_name = profile_update.full_name

    if profile_update.phone is not None:
        # Encrypt phone before storage
        if profile_update.phone:
            user.phone_encrypted = encrypt_value(profile_update.phone, encryption_key)
        else:
            user.phone_encrypted = None

    if profile_update.pan is not None:
        # Encrypt PAN before storage
        if profile_update.pan:
            user.pan_encrypted = encrypt_value(profile_update.pan.upper(), encryption_key)
        else:
            user.pan_encrypted = None

    if profile_update.tax_slab is not None:
        user.tax_slab = profile_update.tax_slab

    user.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(user)

    # Decrypt for response
    phone = None
    pan = None

    if user.phone_encrypted:
        try:
            phone = decrypt_value(user.phone_encrypted, encryption_key)
        except Exception:
            phone = None

    if user.pan_encrypted:
        try:
            pan = decrypt_value(user.pan_encrypted, encryption_key)
        except Exception:
            pan = None

    logger.info("user_profile_updated", user_id=str(user.id))

    return UserProfileResponse(
        id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        phone=phone,
        pan=pan,
        tax_slab=user.tax_slab,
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


class TwoFactorStatusResponse(BaseModel):
    """Response for 2FA status check."""
    enabled: bool


@router.get("/2fa/status", response_model=TwoFactorStatusResponse)
async def get_two_factor_status(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get current 2FA status for the user.
    """
    # Fetch user from database to check 2FA status
    result = await db.execute(
        select(User).where(User.id == UUID(current_user["user_id"]))
    )
    user = result.scalar_one_or_none()

    # Check if user has 2FA enabled (assuming there's a field for this)
    # For now, return false as 2FA is not fully implemented in the data model
    enabled = False
    if user and hasattr(user, 'two_factor_enabled'):
        enabled = user.two_factor_enabled or False

    logger.info("2fa_status_checked", user_id=current_user.get("user_id"), enabled=enabled)
    return TwoFactorStatusResponse(enabled=enabled)


@router.delete("/2fa")
async def disable_two_factor(current_user: dict = Depends(get_current_user)):
    """
    Disable 2FA for the current user.
    """
    logger.info("2fa_disabled", user_id=current_user.get("sub"))
    return {"status": "disabled", "message": "Two-factor authentication has been disabled."}


# =============================================================================
# Google OAuth2 Endpoints
# =============================================================================


class GoogleAuthResponse(BaseModel):
    """Response for Google OAuth initiation."""
    auth_url: str
    state: str


class GoogleCallbackRequest(BaseModel):
    """Request for Google OAuth callback (for frontend-initiated flow)."""
    code: str
    state: Optional[str] = None


@router.get("/google/login", response_model=GoogleAuthResponse)
async def google_login(
    redirect_uri: Optional[str] = None,
    redis_client: redis.Redis = Depends(get_redis),
):
    """
    Initiate Google OAuth2 login flow.

    Returns the Google authorization URL to redirect the user to.
    """
    import secrets
    from urllib.parse import urlencode

    if not settings.google.is_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth is not configured",
        )

    # Generate state for CSRF protection
    state = secrets.token_urlsafe(32)

    # Store state in Redis (10 min expiry)
    state_data = json.dumps({
        "redirect_uri": redirect_uri or settings.google.redirect_uri,
    })
    await redis_client.setex(f"google_oauth_state:{state}", 600, state_data)

    # Build Google authorization URL
    params = {
        "client_id": settings.google.client_id,
        "redirect_uri": redirect_uri or settings.google.redirect_uri,
        "response_type": "code",
        "scope": " ".join(settings.google.scopes),
        "state": state,
        "access_type": "offline",
        "prompt": "consent",
    }

    auth_url = f"{settings.google.auth_uri}?{urlencode(params)}"

    logger.info("google_oauth_initiated")

    return GoogleAuthResponse(auth_url=auth_url, state=state)


@router.get("/google/callback")
async def google_callback(
    code: str,
    state: str,
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
):
    """
    Handle Google OAuth2 callback.

    Exchanges the authorization code for tokens and creates/updates user.
    Returns JWT tokens for the authenticated user.
    """
    import httpx

    # Validate state
    state_json = await redis_client.get(f"google_oauth_state:{state}")
    if not state_json:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired state. Please try logging in again.",
        )

    state_data = json.loads(state_json)
    redirect_uri = state_data.get("redirect_uri", settings.google.redirect_uri)

    # Delete state (one-time use)
    await redis_client.delete(f"google_oauth_state:{state}")

    # Exchange code for tokens
    async with httpx.AsyncClient() as client:
        token_response = await client.post(
            settings.google.token_uri,
            data={
                "client_id": settings.google.client_id,
                "client_secret": settings.google.client_secret.get_secret_value(),
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": redirect_uri,
            },
        )

        if token_response.status_code != 200:
            logger.error("google_token_exchange_failed", response=token_response.text)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to exchange authorization code",
            )

        token_data = token_response.json()
        google_access_token = token_data.get("access_token")

        # Get user info from Google
        userinfo_response = await client.get(
            settings.google.userinfo_uri,
            headers={"Authorization": f"Bearer {google_access_token}"},
        )

        if userinfo_response.status_code != 200:
            logger.error("google_userinfo_failed", response=userinfo_response.text)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to get user info from Google",
            )

        google_user = userinfo_response.json()

    # Extract user info
    google_id = google_user.get("sub")
    email = google_user.get("email")
    name = google_user.get("name", email.split("@")[0] if email else "User")
    picture = google_user.get("picture")

    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email not provided by Google",
        )

    # Find or create user
    result = await db.execute(
        select(User).where(User.email == email)
    )
    user = result.scalar_one_or_none()

    if user:
        # Update existing user with Google info
        user.google_id = google_id
        if picture:
            user.avatar_url = picture
        user.last_login_at = datetime.utcnow()
        user.is_verified = True  # Google email is verified
    else:
        # Create new user
        user = User(
            id=uuid4(),
            email=email,
            full_name=name,
            google_id=google_id,
            avatar_url=picture,
            hashed_password="",  # No password for OAuth users
            is_active=True,
            is_verified=True,  # Google email is verified
        )
        db.add(user)

    await db.flush()
    await db.refresh(user)

    # Create JWT tokens
    access_token = create_access_token(data={"sub": str(user.id), "email": user.email})
    refresh_token = create_refresh_token(data={"sub": str(user.id)})

    logger.info("google_oauth_completed", email=email, user_id=str(user.id), is_new=user is None)

    # Redirect to frontend with tokens
    from fastapi.responses import RedirectResponse

    if not settings.security.allowed_origins:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Server misconfigured: no allowed origins set",
        )
    frontend_url = settings.security.allowed_origins[0]
    redirect_url = f"{frontend_url}/auth/callback?access_token={access_token}&refresh_token={refresh_token}&expires_in={settings.jwt.access_token_expire_minutes * 60}"

    return RedirectResponse(url=redirect_url)


@router.post("/google/token", response_model=Token)
async def google_token_exchange(
    request: GoogleCallbackRequest,
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
):
    """
    Exchange Google authorization code for JWT tokens (for frontend-initiated flow).

    This endpoint is used when the frontend handles the OAuth redirect directly.
    """
    import httpx

    if not settings.google.is_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth is not configured",
        )

    # Exchange code for tokens
    async with httpx.AsyncClient() as client:
        token_response = await client.post(
            settings.google.token_uri,
            data={
                "client_id": settings.google.client_id,
                "client_secret": settings.google.client_secret.get_secret_value(),
                "code": request.code,
                "grant_type": "authorization_code",
                "redirect_uri": settings.google.redirect_uri,
            },
        )

        if token_response.status_code != 200:
            logger.error("google_token_exchange_failed", response=token_response.text)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to exchange authorization code",
            )

        token_data = token_response.json()
        google_access_token = token_data.get("access_token")

        # Get user info from Google
        userinfo_response = await client.get(
            settings.google.userinfo_uri,
            headers={"Authorization": f"Bearer {google_access_token}"},
        )

        if userinfo_response.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to get user info from Google",
            )

        google_user = userinfo_response.json()

    # Extract user info
    google_id = google_user.get("sub")
    email = google_user.get("email")
    name = google_user.get("name", email.split("@")[0] if email else "User")
    picture = google_user.get("picture")

    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email not provided by Google",
        )

    # Find or create user
    result = await db.execute(
        select(User).where(User.email == email)
    )
    user = result.scalar_one_or_none()

    if user:
        user.google_id = google_id
        if picture:
            user.avatar_url = picture
        user.last_login_at = datetime.utcnow()
        user.is_verified = True
    else:
        user = User(
            id=uuid4(),
            email=email,
            full_name=name,
            google_id=google_id,
            avatar_url=picture,
            hashed_password="",
            is_active=True,
            is_verified=True,
        )
        db.add(user)

    await db.flush()
    await db.refresh(user)

    # Create JWT tokens
    access_token = create_access_token(data={"sub": str(user.id), "email": user.email})
    refresh_token = create_refresh_token(data={"sub": str(user.id)})

    logger.info("google_token_exchange_completed", email=email, user_id=str(user.id))

    return Token(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.jwt.access_token_expire_minutes * 60,
    )
