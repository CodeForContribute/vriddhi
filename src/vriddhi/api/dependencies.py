"""
FastAPI Dependency Injection.

Provides reusable dependencies for:
- Database sessions
- Authentication
- Rate limiting
- Service instances
"""

from collections.abc import AsyncGenerator
from datetime import datetime
from functools import lru_cache

import redis.asyncio as redis
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from vriddhi.config import Settings, get_settings
from vriddhi.data.models import User

# Security scheme
security = HTTPBearer()


class TokenData(BaseModel):
    """Decoded token data."""

    user_id: str
    email: str
    exp: datetime
    token_type: str = "access"


class CurrentUser(BaseModel):
    """Current authenticated user."""

    id: str
    email: str
    name: str | None = None
    is_active: bool = True
    is_verified: bool = False
    created_at: datetime | None = None


# Database engine and session factory (lazily initialized)
_engine = None
_async_session_factory = None


def get_engine(settings: Settings = None):
    """Get or create database engine."""
    global _engine
    if _engine is None:
        settings = settings or get_settings()
        _engine = create_async_engine(
            settings.database.async_url,
            echo=settings.debug,
            pool_size=settings.database.pool_size,
            max_overflow=settings.database.max_overflow,
            pool_pre_ping=settings.database.pool_pre_ping,
        )
    return _engine


def get_session_factory(settings: Settings = None):
    """Get or create async session factory."""
    global _async_session_factory
    if _async_session_factory is None:
        engine = get_engine(settings)
        _async_session_factory = async_sessionmaker(
            engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
    return _async_session_factory


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Database session dependency.

    Yields an async database session and ensures cleanup.
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# Redis client (lazily initialized)
_redis_client = None


async def get_redis() -> redis.Redis:
    """
    Redis client dependency.

    Returns a shared Redis connection pool.
    """
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = redis.from_url(
            settings.redis.url,
            encoding="utf-8",
            decode_responses=settings.redis.decode_responses,
        )
    return _redis_client


def decode_token(token: str, settings: Settings) -> TokenData:
    """
    Decode and validate JWT token.

    Args:
        token: JWT token string
        settings: Application settings

    Returns:
        Decoded token data

    Raises:
        HTTPException: If token is invalid or expired
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt.secret_key.get_secret_value(),
            algorithms=[settings.jwt.algorithm],
        )

        user_id = payload.get("sub")
        email = payload.get("email")
        exp = payload.get("exp")
        token_type = payload.get("type", "access")

        if not user_id or not email:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload",
                headers={"WWW-Authenticate": "Bearer"},
            )

        return TokenData(
            user_id=user_id,
            email=email,
            exp=datetime.fromtimestamp(exp),
            token_type=token_type,
        )

    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Could not validate credentials: {e!s}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> CurrentUser:
    """
    Get current authenticated user.

    Validates the JWT token and fetches user from database.

    Args:
        credentials: HTTP Bearer credentials
        db: Database session
        settings: Application settings

    Returns:
        Current user

    Raises:
        HTTPException: If authentication fails
    """
    token = credentials.credentials
    token_data = decode_token(token, settings)

    # Verify it's an access token
    if token_data.token_type != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Fetch user from database
    from sqlalchemy import select

    result = await db.execute(select(User).where(User.id == token_data.user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled",
        )

    return CurrentUser(
        id=str(user.id),
        email=user.email,
        name=user.full_name,
        is_active=user.is_active,
        is_verified=user.is_verified,
        created_at=user.created_at,
    )


async def get_current_active_user(
    current_user: CurrentUser = Depends(get_current_user),
) -> CurrentUser:
    """
    Get current active user.

    Ensures the user account is active.
    """
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user",
        )
    return current_user


async def get_verified_user(
    current_user: CurrentUser = Depends(get_current_user),
) -> CurrentUser:
    """
    Get current verified user.

    Ensures the user email is verified.
    """
    if not get_settings().security.require_email_verification:
        return current_user

    if not current_user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "email_not_verified",
                "message": "Verify your email address to use this feature. "
                "Check your inbox, or request a new link from Settings.",
            },
        )
    return current_user


class RateLimiter:
    """
    Rate limiter dependency.

    Uses Redis sliding window algorithm.
    """

    def __init__(
        self,
        requests_per_minute: int = 100,
        key_prefix: str = "rate_limit",
    ):
        """
        Initialize rate limiter.

        Args:
            requests_per_minute: Maximum requests allowed per minute
            key_prefix: Redis key prefix
        """
        self.requests_per_minute = requests_per_minute
        self.key_prefix = key_prefix
        self.window_seconds = 60

    async def __call__(
        self,
        request: Request,
        redis_client: redis.Redis = Depends(get_redis),
        current_user: CurrentUser | None = None,
    ) -> bool:
        """
        Check rate limit.

        Args:
            request: FastAPI request
            redis_client: Redis client
            current_user: Optional authenticated user

        Returns:
            True if request is allowed

        Raises:
            HTTPException: If rate limit exceeded
        """
        # Determine rate limit key (user ID or IP address)
        identifier = f"user:{current_user.id}" if current_user else f"ip:{request.client.host}"

        key = f"{self.key_prefix}:{identifier}"
        now = datetime.now().timestamp()
        window_start = now - self.window_seconds

        # Use Redis pipeline for atomic operations
        pipe = redis_client.pipeline()

        # Remove old entries outside window
        pipe.zremrangebyscore(key, 0, window_start)

        # Count requests in current window
        pipe.zcard(key)

        # Add current request
        pipe.zadd(key, {str(now): now})

        # Set expiry on key
        pipe.expire(key, self.window_seconds + 1)

        results = await pipe.execute()
        request_count = results[1]

        if request_count >= self.requests_per_minute:
            # Calculate retry-after
            oldest = await redis_client.zrange(key, 0, 0, withscores=True)
            if oldest:
                retry_after = int(self.window_seconds - (now - oldest[0][1]))
            else:
                retry_after = self.window_seconds

            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded",
                headers={"Retry-After": str(max(1, retry_after))},
            )

        return True


# Pre-configured rate limiters
rate_limit_default = RateLimiter(requests_per_minute=100)
rate_limit_auth = RateLimiter(requests_per_minute=20, key_prefix="rate_limit:auth")
rate_limit_optimization = RateLimiter(requests_per_minute=10, key_prefix="rate_limit:optimize")


class Pagination:
    """Pagination parameters."""

    def __init__(
        self,
        page: int = 1,
        page_size: int = 20,
        max_page_size: int = 100,
    ):
        """
        Initialize pagination.

        Args:
            page: Page number (1-indexed)
            page_size: Items per page
            max_page_size: Maximum allowed page size
        """
        self.page = max(1, page)
        self.page_size = min(max(1, page_size), max_page_size)

    @property
    def offset(self) -> int:
        """Calculate SQL offset."""
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        """Get SQL limit."""
        return self.page_size


def get_pagination(
    page: int = 1,
    page_size: int = 20,
) -> Pagination:
    """
    Pagination dependency.

    Args:
        page: Page number (query param)
        page_size: Items per page (query param)

    Returns:
        Pagination instance
    """
    return Pagination(page=page, page_size=page_size)


# Service dependencies (lazy initialization)


@lru_cache
def get_regime_detector():
    """Get regime detector instance."""
    from vriddhi.risk.regime_detector import RegimeDetector

    return RegimeDetector()


@lru_cache
def get_factor_model():
    """Get factor model instance."""
    from vriddhi.risk.factor_model import IndianFactorModel

    return IndianFactorModel()


@lru_cache
def get_stress_tester():
    """Get stress tester instance."""
    from vriddhi.risk.stress_test import StressTester

    return StressTester()


@lru_cache
def get_tax_lot_tracker():
    """Get tax lot tracker instance."""
    from vriddhi.tax.lot_tracker import TaxLotTracker

    return TaxLotTracker()


@lru_cache
def get_tax_optimizer():
    """Get tax optimizer instance."""
    from vriddhi.tax.optimizer import TaxOptimizer

    return TaxOptimizer()


async def get_broker_adapter(
    broker_type: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get broker adapter for user.

    Fetches broker credentials and returns appropriate adapter.

    Args:
        broker_type: Broker identifier (zerodha, upstox, groww)
        current_user: Current authenticated user
        db: Database session

    Returns:
        Configured broker adapter

    Raises:
        HTTPException: If broker not connected or credentials invalid
    """
    from uuid import UUID as PyUUID

    from sqlalchemy import select

    from vriddhi.data.models import BrokerConnection
    from vriddhi.execution.brokers.groww import GrowwAdapter
    from vriddhi.execution.brokers.upstox import UpstoxAdapter
    from vriddhi.execution.brokers.zerodha import ZerodhaAdapter

    # Fetch broker connection
    result = await db.execute(
        select(BrokerConnection).where(
            BrokerConnection.user_id == PyUUID(current_user.id),
            BrokerConnection.broker == broker_type,
            BrokerConnection.is_active.is_(True),
        )
    )
    connection = result.scalar_one_or_none()

    if not connection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Broker {broker_type} not connected",
        )

    # Create appropriate adapter
    # Note: Adapters need API credentials from environment/config
    settings = get_settings()

    adapters = {
        "zerodha": lambda: ZerodhaAdapter(
            api_key=settings.brokers.zerodha_api_key,
            api_secret=settings.brokers.zerodha_api_secret.get_secret_value(),
        ),
        "upstox": lambda: UpstoxAdapter(
            client_id="",
            client_secret="",
        ),
        "groww": lambda: GrowwAdapter(paper_trading=False),
    }

    if broker_type not in adapters:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported broker: {broker_type}",
        )

    adapter = adapters[broker_type]()

    # Set auth token if available (decrypt stored tokens)
    if connection.access_token_encrypted:
        from vriddhi.execution.brokers.base import AuthToken, BrokerType
        from vriddhi.utils.encryption import decrypt_value

        # Decrypt stored tokens
        access_token = decrypt_value(
            connection.access_token_encrypted, settings.security.encryption_key.get_secret_value()
        )
        refresh_token = None
        if connection.refresh_token_encrypted:
            refresh_token = decrypt_value(
                connection.refresh_token_encrypted,
                settings.security.encryption_key.get_secret_value(),
            )

        # Kite access tokens expire every morning and cannot be refreshed, so
        # an expired connection needs the user to sign in at the broker again.
        if connection.token_expires_at:
            expires_at = connection.token_expires_at
            now = datetime.now(expires_at.tzinfo) if expires_at.tzinfo else datetime.utcnow()
            if expires_at <= now:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail={
                        "code": "broker_reauth_required",
                        "message": f"Your {broker_type} session has expired. "
                        "Reconnect to continue syncing.",
                    },
                )

        adapter.auth_token = AuthToken(
            access_token=access_token,
            refresh_token=refresh_token,
            # Enum values are lowercase; .upper() raises ValueError here.
            broker=BrokerType(broker_type.lower()),
            user_id=connection.broker_user_id or "",
            user_name="",
            email=current_user.email,
            expires_at=connection.token_expires_at,
            scopes=[],
        )

    return adapter
