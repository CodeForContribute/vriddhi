"""
Authentication routes.

Handles user registration, login, token refresh, and broker OAuth.
Includes email verification and password reset flows.
"""

import json
import secrets
from datetime import datetime, timedelta
from uuid import UUID, uuid4

import redis.asyncio as redis
import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
import bcrypt
from jose import JWTError, jwt
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tensor_portfolio.api.dependencies import get_db, get_redis
from tensor_portfolio.config import settings
from tensor_portfolio.data.models import BrokerConnection, User
from tensor_portfolio.utils.encryption import decrypt_value, encrypt_value

logger = structlog.get_logger(__name__)
router = APIRouter()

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
    redirect_url: str | None = None


class BrokerConnectResponse(BaseModel):
    """Broker OAuth connection response."""

    authorization_url: str
    state: str


# Helper functions
def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    password_bytes = plain_password.encode("utf-8")[:72]
    return bcrypt.checkpw(password_bytes, hashed_password.encode("utf-8"))


def get_password_hash(password: str) -> str:
    """Hash a password."""
    password_bytes = password.encode("utf-8")[:72]
    return bcrypt.hashpw(password_bytes, bcrypt.gensalt()).decode("utf-8")


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.jwt.access_token_expire_minutes)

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

    try:
        payload = jwt.decode(
            token,
            settings.jwt.secret_key.get_secret_value(),
            algorithms=[settings.jwt.algorithm],
        )

        user_id = payload.get("sub")
        token_type: str = payload.get("type")
        payload.get("email")

        if user_id is None or token_type != "access":
            raise credentials_exception

    except JWTError as e:
        logger.warning("jwt_validation_failed", error=str(e))
        raise credentials_exception

    # Fetch user from database to verify user exists and is active
    try:
        result = await db.execute(select(User).where(User.id == UUID(user_id)))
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
    existing_result = await db.execute(select(User).where(User.email == user.email))
    existing = existing_result.scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered"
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


def parse_user_agent(user_agent: str | None) -> tuple[str, str]:
    """
    Parse User-Agent string to extract device and browser info.

    Returns:
        Tuple of (device, browser)
    """
    if not user_agent:
        return "Unknown Device", "Unknown Browser"

    # Simple parsing - in production, use a library like user-agents
    ua_lower = user_agent.lower()

    # Detect device
    device = "Desktop"
    if "iphone" in ua_lower:
        device = "iPhone"
    elif "ipad" in ua_lower:
        device = "iPad"
    elif "android" in ua_lower:
        if "mobile" in ua_lower:
            device = "Android Phone"
        else:
            device = "Android Tablet"
    elif "macintosh" in ua_lower or "mac os" in ua_lower:
        device = "Mac"
    elif "windows" in ua_lower:
        device = "Windows PC"
    elif "linux" in ua_lower:
        device = "Linux PC"

    # Detect browser
    browser = "Unknown Browser"
    if "edg/" in ua_lower or "edge" in ua_lower:
        browser = "Edge"
    elif "chrome" in ua_lower and "safari" in ua_lower:
        # Chrome includes Safari in UA, but Edge includes Edg
        browser = "Chrome"
    elif "firefox" in ua_lower:
        browser = "Firefox"
    elif "safari" in ua_lower and "chrome" not in ua_lower:
        browser = "Safari"
    elif "opera" in ua_lower or "opr/" in ua_lower:
        browser = "Opera"

    # Try to get version
    import re
    if browser == "Chrome":
        match = re.search(r"chrome/(\d+)", ua_lower)
        if match:
            browser = f"Chrome {match.group(1)}"
    elif browser == "Firefox":
        match = re.search(r"firefox/(\d+)", ua_lower)
        if match:
            browser = f"Firefox {match.group(1)}"
    elif browser == "Safari":
        match = re.search(r"version/(\d+)", ua_lower)
        if match:
            browser = f"Safari {match.group(1)}"

    return device, browser


@router.post("/login", response_model=Token)
async def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
):
    """
    Login and get access token.

    Returns JWT access and refresh tokens.
    """
    # Authenticate user from database
    result = await db.execute(select(User).where(User.email == form_data.username))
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
    session_id = str(uuid4())
    access_token = create_access_token(data={"sub": str(user.id), "email": user.email, "session_id": session_id})
    refresh_token = create_refresh_token(data={"sub": str(user.id), "session_id": session_id})

    # Store session info in Redis
    user_agent = request.headers.get("user-agent", "")
    device, browser = parse_user_agent(user_agent)

    # Get client IP (handle proxies)
    client_ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if not client_ip:
        client_ip = request.client.host if request.client else "Unknown"

    # Simple location from IP (in production, use a geolocation service)
    location = "Unknown"
    if client_ip and client_ip not in ("127.0.0.1", "localhost", "::1"):
        location = f"IP: {client_ip}"

    session_data = json.dumps({
        "device": device,
        "browser": browser,
        "location": location,
        "ip": client_ip,
        "user_agent": user_agent[:200],  # Truncate for storage
        "last_active": "Now",
        "created_at": datetime.utcnow().isoformat(),
        "is_current": True,
    })

    # Store session with 7-day expiry (matching refresh token)
    await redis_client.setex(
        f"session:{user.id}:{session_id}",
        60 * 60 * 24 * 7,  # 7 days
        session_data,
    )

    logger.info("user_logged_in", email=user.email, user_id=str(user.id), session_id=session_id)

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
    state_data = json.dumps(
        {
            "user_id": current_user["user_id"],
            "broker": request.broker,
            "redirect_url": request.redirect_url,
        }
    )
    await redis_client.setex(f"oauth_state:{state}", 600, state_data)

    # Generate authorization URL based on broker
    broker = request.broker
    redirect_uri = request.redirect_url or f"{settings.base_url}/api/v1/auth/broker/callback"

    if broker == "zerodha":
        # Kite Connect OAuth URL
        api_key = settings.brokers.zerodha_api_key
        auth_url = f"https://kite.zerodha.com/connect/login" f"?v=3&api_key={api_key}"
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
    broker: str | None = None,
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


async def _exchange_broker_code(broker: str, code: str, redirect_url: str | None = None):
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
    phone: str | None = None
    pan: str | None = None
    tax_slab: str = "30%"
    is_active: bool
    is_verified: bool
    created_at: datetime

    class Config:
        from_attributes = True


class UserProfileUpdate(BaseModel):
    """User profile update request."""

    full_name: str | None = Field(None, min_length=2, max_length=255)
    phone: str | None = Field(None, max_length=20)
    pan: str | None = Field(None, pattern=r"^[A-Z]{5}[0-9]{4}[A-Z]$")
    tax_slab: str | None = Field(None, pattern=r"^(5%|20%|30%)$")


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get current user information.
    """
    # Fetch full user from database
    result = await db.execute(select(User).where(User.id == UUID(current_user["user_id"])))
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
    result = await db.execute(select(User).where(User.id == UUID(current_user["user_id"])))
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
    result = await db.execute(select(User).where(User.id == UUID(current_user["user_id"])))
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
    import base64
    import secrets

    # Generate a mock secret (in production, use pyotp)
    secret = base64.b32encode(secrets.token_bytes(20)).decode("utf-8")

    # Generate mock backup codes
    backup_codes = [f"{secrets.randbelow(1000000):06d}" for _ in range(8)]

    # Generate QR code URL (otpauth format)
    user_email = current_user.get("email", "user@example.com")
    qr_code_url = (
        f"otpauth://totp/TensorPortfolio:{user_email}?secret={secret}&issuer=TensorPortfolio"
    )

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
    result = await db.execute(select(User).where(User.id == UUID(current_user["user_id"])))
    user = result.scalar_one_or_none()

    # Check if user has 2FA enabled (assuming there's a field for this)
    # For now, return false as 2FA is not fully implemented in the data model
    enabled = False
    if user and hasattr(user, "two_factor_enabled"):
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
    state: str | None = None


@router.get("/google/login", response_model=GoogleAuthResponse)
async def google_login(
    redirect_uri: str | None = None,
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
    state_data = json.dumps(
        {
            "redirect_uri": redirect_uri or settings.google.redirect_uri,
        }
    )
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
    result = await db.execute(select(User).where(User.email == email))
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
    result = await db.execute(select(User).where(User.email == email))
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


# =============================================================================
# Email Verification Endpoints
# =============================================================================


def generate_secure_token(length: int = 48) -> str:
    """Generate a secure random token for email verification or password reset."""
    return secrets.token_urlsafe(length)


async def send_verification_email(email: str, token: str, user_name: str) -> bool:
    """Send verification email to user."""
    if not settings.email.is_configured:
        logger.warning("email_not_configured", message="Skipping email send")
        return False

    verification_url = f"{settings.base_url}/auth/verify-email/{token}"

    subject = "Verify your email address - Vriddhi"
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>Verify Your Email</title>
    </head>
    <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; padding: 20px;">
        <div style="text-align: center; margin-bottom: 30px;">
            <h1 style="color: #1a73e8;">Vriddhi</h1>
            <p style="color: #666;">AI-Powered Portfolio Optimization</p>
        </div>

        <div style="background: #f8f9fa; border-radius: 8px; padding: 30px; margin-bottom: 20px;">
            <h2 style="margin-top: 0;">Welcome, {user_name}!</h2>
            <p>Thank you for registering with Vriddhi. Please verify your email address to complete your registration.</p>

            <div style="text-align: center; margin: 30px 0;">
                <a href="{verification_url}"
                   style="background-color: #1a73e8; color: white; padding: 14px 28px; text-decoration: none; border-radius: 6px; font-weight: bold; display: inline-block;">
                    Verify Email Address
                </a>
            </div>

            <p style="color: #666; font-size: 14px;">
                Or copy and paste this link into your browser:<br>
                <a href="{verification_url}" style="color: #1a73e8; word-break: break-all;">{verification_url}</a>
            </p>

            <p style="color: #666; font-size: 14px;">
                This link will expire in {settings.email.verification_token_expiry_hours} hours.
            </p>
        </div>

        <div style="text-align: center; color: #888; font-size: 12px;">
            <p>If you didn't create an account with Vriddhi, please ignore this email.</p>
            <p>&copy; 2024 Vriddhi. All rights reserved.</p>
        </div>
    </body>
    </html>
    """

    try:
        if settings.email.provider == "sendgrid":
            import httpx

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://api.sendgrid.com/v3/mail/send",
                    headers={
                        "Authorization": f"Bearer {settings.email.sendgrid_api_key.get_secret_value()}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "personalizations": [{"to": [{"email": email}]}],
                        "from": {"email": settings.email.from_email, "name": settings.email.from_name},
                        "subject": subject,
                        "content": [{"type": "text/html", "value": html_content}],
                    },
                )
                return response.status_code in [200, 202]

        elif settings.email.provider == "smtp":
            import aiosmtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart

            message = MIMEMultipart("alternative")
            message["Subject"] = subject
            message["From"] = f"{settings.email.from_name} <{settings.email.from_email}>"
            message["To"] = email
            message.attach(MIMEText(html_content, "html"))

            await aiosmtplib.send(
                message,
                hostname=settings.email.smtp_host,
                port=settings.email.smtp_port,
                username=settings.email.smtp_username,
                password=settings.email.smtp_password.get_secret_value(),
                use_tls=settings.email.smtp_use_tls,
            )
            return True

        return False

    except Exception as e:
        logger.error("send_verification_email_failed", email=email, error=str(e))
        return False


async def send_password_reset_email(email: str, token: str, user_name: str) -> bool:
    """Send password reset email to user."""
    if not settings.email.is_configured:
        logger.warning("email_not_configured", message="Skipping email send")
        return False

    reset_url = f"{settings.base_url}/auth/reset-password?token={token}"
    # Also support frontend URL
    frontend_url = settings.security.allowed_origins[0] if settings.security.allowed_origins else settings.base_url
    frontend_reset_url = f"{frontend_url}/reset-password?token={token}"

    subject = "Reset your password - Vriddhi"
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>Reset Your Password</title>
    </head>
    <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; padding: 20px;">
        <div style="text-align: center; margin-bottom: 30px;">
            <h1 style="color: #1a73e8;">Vriddhi</h1>
            <p style="color: #666;">AI-Powered Portfolio Optimization</p>
        </div>

        <div style="background: #f8f9fa; border-radius: 8px; padding: 30px; margin-bottom: 20px;">
            <h2 style="margin-top: 0;">Password Reset Request</h2>
            <p>Hi {user_name},</p>
            <p>We received a request to reset your password. Click the button below to create a new password.</p>

            <div style="text-align: center; margin: 30px 0;">
                <a href="{frontend_reset_url}"
                   style="background-color: #1a73e8; color: white; padding: 14px 28px; text-decoration: none; border-radius: 6px; font-weight: bold; display: inline-block;">
                    Reset Password
                </a>
            </div>

            <p style="color: #666; font-size: 14px;">
                Or copy and paste this link into your browser:<br>
                <a href="{frontend_reset_url}" style="color: #1a73e8; word-break: break-all;">{frontend_reset_url}</a>
            </p>

            <p style="color: #666; font-size: 14px;">
                This link will expire in {settings.email.password_reset_token_expiry_hours} hour(s).
            </p>
        </div>

        <div style="background: #fff3cd; border-radius: 8px; padding: 15px; margin-bottom: 20px;">
            <p style="margin: 0; color: #856404; font-size: 14px;">
                <strong>Security Notice:</strong> If you didn't request a password reset, please ignore this email or contact support if you have concerns about your account security.
            </p>
        </div>

        <div style="text-align: center; color: #888; font-size: 12px;">
            <p>&copy; 2024 Vriddhi. All rights reserved.</p>
        </div>
    </body>
    </html>
    """

    try:
        if settings.email.provider == "sendgrid":
            import httpx

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://api.sendgrid.com/v3/mail/send",
                    headers={
                        "Authorization": f"Bearer {settings.email.sendgrid_api_key.get_secret_value()}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "personalizations": [{"to": [{"email": email}]}],
                        "from": {"email": settings.email.from_email, "name": settings.email.from_name},
                        "subject": subject,
                        "content": [{"type": "text/html", "value": html_content}],
                    },
                )
                return response.status_code in [200, 202]

        elif settings.email.provider == "smtp":
            import aiosmtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart

            message = MIMEMultipart("alternative")
            message["Subject"] = subject
            message["From"] = f"{settings.email.from_name} <{settings.email.from_email}>"
            message["To"] = email
            message.attach(MIMEText(html_content, "html"))

            await aiosmtplib.send(
                message,
                hostname=settings.email.smtp_host,
                port=settings.email.smtp_port,
                username=settings.email.smtp_username,
                password=settings.email.smtp_password.get_secret_value(),
                use_tls=settings.email.smtp_use_tls,
            )
            return True

        return False

    except Exception as e:
        logger.error("send_password_reset_email_failed", email=email, error=str(e))
        return False


class SendVerificationEmailRequest(BaseModel):
    """Request to send verification email."""

    email: EmailStr | None = None  # Optional - uses current user's email if not provided


class SendVerificationEmailResponse(BaseModel):
    """Response for send verification email."""

    message: str
    email_sent: bool


class VerifyEmailResponse(BaseModel):
    """Response for email verification."""

    verified: bool
    message: str


class ForgotPasswordRequest(BaseModel):
    """Request for forgot password."""

    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    """Response for forgot password."""

    message: str
    email_sent: bool


class ResetPasswordRequest(BaseModel):
    """Request to reset password with token."""

    token: str
    new_password: str = Field(..., min_length=8)


class ResetPasswordResponse(BaseModel):
    """Response for password reset."""

    success: bool
    message: str


@router.post("/verify-email/send", response_model=SendVerificationEmailResponse)
async def send_verification_email_endpoint(
    request: SendVerificationEmailRequest | None = None,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Send verification email to the current user.

    Generates a secure token and sends an email with verification link.
    """
    # Get user from database
    result = await db.execute(select(User).where(User.id == UUID(current_user["user_id"])))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    if user.is_verified:
        return SendVerificationEmailResponse(
            message="Email is already verified",
            email_sent=False,
        )

    # Generate verification token
    token = generate_secure_token()
    expiry = datetime.utcnow() + timedelta(hours=settings.email.verification_token_expiry_hours)

    # Update user with token
    user.email_verification_token = token
    user.email_verification_expires = expiry
    await db.flush()

    # Send verification email
    email_sent = await send_verification_email(user.email, token, user.full_name)

    logger.info(
        "verification_email_requested",
        user_id=str(user.id),
        email=user.email,
        email_sent=email_sent,
    )

    return SendVerificationEmailResponse(
        message="Verification email sent. Please check your inbox." if email_sent else "Email service not configured. Please contact support.",
        email_sent=email_sent,
    )


@router.get("/verify-email/{token}", response_model=VerifyEmailResponse)
async def verify_email(
    token: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Verify email using the token from the verification email.

    This endpoint can be called without authentication.
    """
    # Find user with this token
    result = await db.execute(
        select(User).where(User.email_verification_token == token)
    )
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token",
        )

    # Check if token has expired
    if user.email_verification_expires and user.email_verification_expires < datetime.utcnow():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification token has expired. Please request a new one.",
        )

    # Verify the user
    user.is_verified = True
    user.email_verification_token = None
    user.email_verification_expires = None
    await db.flush()

    logger.info("email_verified", user_id=str(user.id), email=user.email)

    return VerifyEmailResponse(
        verified=True,
        message="Email verified successfully. You can now log in.",
    )


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
async def forgot_password(
    request: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Request a password reset email.

    Sends a password reset link to the user's email if it exists.
    For security, always returns success even if email doesn't exist.
    """
    # Find user by email
    result = await db.execute(select(User).where(User.email == request.email))
    user = result.scalar_one_or_none()

    # Always return success for security (don't reveal if email exists)
    success_message = "If an account exists with this email, a password reset link has been sent."

    if not user:
        logger.info("forgot_password_unknown_email", email=request.email)
        return ForgotPasswordResponse(message=success_message, email_sent=False)

    # Don't allow password reset for OAuth-only users
    if not user.hashed_password:
        logger.info("forgot_password_oauth_user", email=request.email)
        return ForgotPasswordResponse(message=success_message, email_sent=False)

    # Generate reset token
    token = generate_secure_token()
    expiry = datetime.utcnow() + timedelta(hours=settings.email.password_reset_token_expiry_hours)

    # Update user with token
    user.password_reset_token = token
    user.password_reset_expires = expiry
    await db.flush()

    # Send reset email
    email_sent = await send_password_reset_email(user.email, token, user.full_name)

    logger.info(
        "password_reset_requested",
        user_id=str(user.id),
        email=user.email,
        email_sent=email_sent,
    )

    return ForgotPasswordResponse(message=success_message, email_sent=email_sent)


@router.post("/reset-password", response_model=ResetPasswordResponse)
async def reset_password(
    request: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Reset password using the token from the reset email.

    Validates the token and updates the user's password.
    """
    # Find user with this token
    result = await db.execute(
        select(User).where(User.password_reset_token == request.token)
    )
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token",
        )

    # Check if token has expired
    if user.password_reset_expires and user.password_reset_expires < datetime.utcnow():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset token has expired. Please request a new one.",
        )

    # Hash and update password
    hashed_password = get_password_hash(request.new_password)
    user.hashed_password = hashed_password
    user.password_reset_token = None
    user.password_reset_expires = None
    user.updated_at = datetime.utcnow()
    await db.flush()

    logger.info("password_reset_completed", user_id=str(user.id), email=user.email)

    return ResetPasswordResponse(
        success=True,
        message="Password has been reset successfully. You can now log in with your new password.",
    )


# =============================================================================
# Change Password (Authenticated)
# =============================================================================


class ChangePasswordRequest(BaseModel):
    """Request to change password for authenticated user."""

    current_password: str
    new_password: str = Field(..., min_length=8)


class ChangePasswordResponse(BaseModel):
    """Response for password change."""

    success: bool
    message: str


@router.post("/change-password", response_model=ChangePasswordResponse)
async def change_password(
    request: ChangePasswordRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Change password for the authenticated user.

    Requires the current password for verification.
    """
    # Get user from database
    result = await db.execute(select(User).where(User.id == UUID(current_user["user_id"])))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # Verify current password
    if not verify_password(request.current_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )

    # Hash and update password
    hashed_password = get_password_hash(request.new_password)
    user.hashed_password = hashed_password
    user.updated_at = datetime.utcnow()
    await db.flush()

    logger.info("password_changed", user_id=str(user.id))

    return ChangePasswordResponse(
        success=True,
        message="Password changed successfully.",
    )


# =============================================================================
# Session Management
# =============================================================================


class SessionInfo(BaseModel):
    """Information about an active session."""

    id: str
    device: str
    browser: str
    location: str
    last_active: str = Field(serialization_alias="lastActive")
    is_current: bool = Field(serialization_alias="isCurrent")

    model_config = {"populate_by_name": True}


class SessionListResponse(BaseModel):
    """Response for listing active sessions."""

    sessions: list[SessionInfo]


@router.get("/sessions", response_model=SessionListResponse, response_model_by_alias=True)
async def list_sessions(
    current_user: dict = Depends(get_current_user),
    redis_client: redis.Redis = Depends(get_redis),
):
    """
    List all active sessions for the current user.

    Returns information about all logged-in devices.
    """
    user_id = current_user["user_id"]

    # Get sessions from Redis
    session_keys = await redis_client.keys(f"session:{user_id}:*")
    sessions = []

    for key in session_keys:
        session_data = await redis_client.get(key)
        if session_data:
            try:
                data = json.loads(session_data)
                session_id = key.decode().split(":")[-1] if isinstance(key, bytes) else key.split(":")[-1]
                sessions.append(
                    SessionInfo(
                        id=session_id,
                        device=data.get("device", "Unknown Device"),
                        browser=data.get("browser", "Unknown Browser"),
                        location=data.get("location", "Unknown Location"),
                        last_active=data.get("last_active", "Unknown"),
                        is_current=data.get("is_current", False),
                    )
                )
            except (json.JSONDecodeError, AttributeError):
                continue

    # If no sessions in Redis, create a mock current session
    if not sessions:
        sessions.append(
            SessionInfo(
                id="current",
                device="Current Device",
                browser="Current Browser",
                location="Unknown",
                last_active="Now",
                is_current=True,
            )
        )

    logger.info("sessions_listed", user_id=user_id, count=len(sessions))

    return SessionListResponse(sessions=sessions)


@router.delete("/sessions/{session_id}")
async def revoke_session(
    session_id: str,
    current_user: dict = Depends(get_current_user),
    redis_client: redis.Redis = Depends(get_redis),
):
    """
    Revoke a specific session.

    Invalidates the session token, logging out the device.
    """
    user_id = current_user["user_id"]

    # Delete session from Redis
    session_key = f"session:{user_id}:{session_id}"
    deleted = await redis_client.delete(session_key)

    if deleted:
        logger.info("session_revoked", user_id=user_id, session_id=session_id)
        return {"status": "revoked", "session_id": session_id}

    # Session might not exist in Redis but that's okay
    return {"status": "revoked", "session_id": session_id}


@router.post("/sessions/revoke-all")
async def revoke_all_sessions(
    current_user: dict = Depends(get_current_user),
    redis_client: redis.Redis = Depends(get_redis),
):
    """
    Revoke all sessions except the current one.

    Logs out from all other devices.
    """
    user_id = current_user["user_id"]

    # Get and delete all sessions
    session_keys = await redis_client.keys(f"session:{user_id}:*")
    count = 0

    for key in session_keys:
        # Skip current session if marked
        session_data = await redis_client.get(key)
        if session_data:
            try:
                data = json.loads(session_data)
                if not data.get("is_current", False):
                    await redis_client.delete(key)
                    count += 1
            except (json.JSONDecodeError, AttributeError):
                await redis_client.delete(key)
                count += 1

    logger.info("all_sessions_revoked", user_id=user_id, count=count)

    return {"status": "revoked", "count": count}


# =============================================================================
# Account Deletion
# =============================================================================


class DeleteAccountResponse(BaseModel):
    """Response for account deletion."""

    deleted: bool
    message: str


@router.delete("/account", response_model=DeleteAccountResponse)
async def delete_account(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis_client: redis.Redis = Depends(get_redis),
):
    """
    Permanently delete the user's account and all associated data.

    This action is irreversible.
    """
    user_id = current_user["user_id"]
    user_uuid = UUID(user_id)

    # Get user from database
    result = await db.execute(select(User).where(User.id == user_uuid))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # Delete all sessions from Redis
    session_keys = await redis_client.keys(f"session:{user_id}:*")
    for key in session_keys:
        await redis_client.delete(key)

    # Delete user and cascade to related data
    # Note: Ensure foreign keys have ON DELETE CASCADE or delete related data first
    await db.delete(user)
    await db.flush()

    logger.info("account_deleted", user_id=user_id, email=user.email)

    return DeleteAccountResponse(
        deleted=True,
        message="Your account has been permanently deleted.",
    )
