"""
JWT Authentication Middleware.

Provides request-level JWT validation and user context injection.
"""

import time
from typing import Optional, Callable
from datetime import datetime

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse
from jose import jwt, JWTError
import structlog

from tensor_portfolio.config import get_settings

logger = structlog.get_logger(__name__)


class JWTMiddleware(BaseHTTPMiddleware):
    """
    JWT Authentication Middleware.

    Validates JWT tokens and injects user context into request state.
    Allows public endpoints to pass through without authentication.
    """

    # Endpoints that don't require authentication
    PUBLIC_PATHS = {
        "/",
        "/health",
        "/ready",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/api/v1/auth/login",
        "/api/v1/auth/register",
        "/api/v1/auth/refresh",
        "/api/v1/auth/password-reset",
        "/api/v1/auth/password-reset/confirm",
        "/api/v1/auth/broker/callback",
    }

    # Path prefixes that don't require authentication
    PUBLIC_PREFIXES = {
        "/static/",
        "/api/v1/public/",
    }

    def __init__(self, app, settings=None):
        """
        Initialize JWT middleware.

        Args:
            app: ASGI application
            settings: Optional settings override
        """
        super().__init__(app)
        self.settings = settings or get_settings()

    async def dispatch(
        self,
        request: Request,
        call_next: Callable,
    ) -> Response:
        """
        Process request through middleware.

        Args:
            request: Incoming request
            call_next: Next middleware/handler

        Returns:
            Response from downstream handler
        """
        path = request.url.path

        # Check if path is public
        if self._is_public_path(path):
            return await call_next(request)

        # Extract token from Authorization header
        auth_header = request.headers.get("Authorization")
        if not auth_header:
            return self._unauthorized_response("Missing authorization header")

        # Validate Bearer token format
        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return self._unauthorized_response("Invalid authorization header format")

        token = parts[1]

        # Validate and decode token
        try:
            payload = self._decode_token(token)
        except JWTError as e:
            logger.warning("jwt_validation_failed", error=str(e), path=path)
            return self._unauthorized_response(f"Invalid token: {str(e)}")

        # Check token type
        if payload.get("type") != "access":
            return self._unauthorized_response("Invalid token type")

        # Check expiration
        exp = payload.get("exp")
        if exp and datetime.fromtimestamp(exp) < datetime.now():
            return self._unauthorized_response("Token expired")

        # Inject user context into request state
        request.state.user_id = payload.get("sub")
        request.state.user_email = payload.get("email")
        request.state.token_payload = payload

        # Continue processing
        return await call_next(request)

    def _is_public_path(self, path: str) -> bool:
        """Check if path is public (no auth required)."""
        # Exact match
        if path in self.PUBLIC_PATHS:
            return True

        # Prefix match
        for prefix in self.PUBLIC_PREFIXES:
            if path.startswith(prefix):
                return True

        return False

    def _decode_token(self, token: str) -> dict:
        """
        Decode and validate JWT token.

        Args:
            token: JWT token string

        Returns:
            Decoded payload

        Raises:
            JWTError: If token is invalid
        """
        return jwt.decode(
            token,
            self.settings.jwt_secret_key,
            algorithms=[self.settings.jwt_algorithm],
            options={
                "verify_exp": True,
                "verify_iat": True,
                "require": ["sub", "email", "exp", "type"],
            },
        )

    def _unauthorized_response(self, detail: str) -> JSONResponse:
        """Create 401 unauthorized response."""
        return JSONResponse(
            status_code=401,
            content={"detail": detail},
            headers={"WWW-Authenticate": "Bearer"},
        )


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Rate Limiting Middleware.

    Implements sliding window rate limiting using Redis.
    """

    def __init__(
        self,
        app,
        redis_client=None,
        requests_per_minute: int = 100,
        burst_limit: int = 20,
    ):
        """
        Initialize rate limiter.

        Args:
            app: ASGI application
            redis_client: Redis client for state storage
            requests_per_minute: Base rate limit
            burst_limit: Maximum burst requests
        """
        super().__init__(app)
        self.redis = redis_client
        self.rate_limit = requests_per_minute
        self.burst_limit = burst_limit
        self.window_seconds = 60

    async def dispatch(
        self,
        request: Request,
        call_next: Callable,
    ) -> Response:
        """Process request through rate limiter."""
        # Skip if Redis not configured
        if not self.redis:
            return await call_next(request)

        # Determine identifier (user ID or IP)
        user_id = getattr(request.state, "user_id", None)
        if user_id:
            identifier = f"user:{user_id}"
        else:
            client_ip = request.client.host if request.client else "unknown"
            identifier = f"ip:{client_ip}"

        key = f"rate_limit:{identifier}"
        now = time.time()

        try:
            # Atomic rate limit check
            pipe = self.redis.pipeline()
            pipe.zremrangebyscore(key, 0, now - self.window_seconds)
            pipe.zcard(key)
            pipe.zadd(key, {str(now): now})
            pipe.expire(key, self.window_seconds + 1)
            results = await pipe.execute()

            request_count = results[1]

            if request_count >= self.rate_limit:
                # Calculate retry-after
                oldest = await self.redis.zrange(key, 0, 0, withscores=True)
                if oldest:
                    retry_after = int(self.window_seconds - (now - oldest[0][1]))
                else:
                    retry_after = self.window_seconds

                logger.warning(
                    "rate_limit_exceeded",
                    identifier=identifier,
                    count=request_count,
                )

                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded"},
                    headers={
                        "Retry-After": str(max(1, retry_after)),
                        "X-RateLimit-Limit": str(self.rate_limit),
                        "X-RateLimit-Remaining": "0",
                        "X-RateLimit-Reset": str(int(now + retry_after)),
                    },
                )

            # Add rate limit headers
            response = await call_next(request)
            response.headers["X-RateLimit-Limit"] = str(self.rate_limit)
            response.headers["X-RateLimit-Remaining"] = str(
                self.rate_limit - request_count - 1
            )
            response.headers["X-RateLimit-Reset"] = str(
                int(now + self.window_seconds)
            )
            return response

        except Exception as e:
            # On Redis error, allow request through
            logger.error("rate_limit_error", error=str(e))
            return await call_next(request)


class CORSMiddleware(BaseHTTPMiddleware):
    """
    CORS Middleware.

    Handles Cross-Origin Resource Sharing headers.
    """

    def __init__(
        self,
        app,
        allow_origins: list[str] = None,
        allow_methods: list[str] = None,
        allow_headers: list[str] = None,
        allow_credentials: bool = True,
        max_age: int = 600,
    ):
        """
        Initialize CORS middleware.

        Args:
            app: ASGI application
            allow_origins: Allowed origins (default: all)
            allow_methods: Allowed methods (default: common methods)
            allow_headers: Allowed headers (default: common headers)
            allow_credentials: Allow credentials
            max_age: Preflight cache max age
        """
        super().__init__(app)
        self.allow_origins = allow_origins or ["*"]
        self.allow_methods = allow_methods or [
            "GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"
        ]
        self.allow_headers = allow_headers or [
            "Authorization",
            "Content-Type",
            "Accept",
            "Origin",
            "X-Requested-With",
            "X-Request-ID",
        ]
        self.allow_credentials = allow_credentials
        self.max_age = max_age

    async def dispatch(
        self,
        request: Request,
        call_next: Callable,
    ) -> Response:
        """Process request with CORS headers."""
        origin = request.headers.get("origin")

        # Handle preflight
        if request.method == "OPTIONS":
            response = Response(status_code=200)
        else:
            response = await call_next(request)

        # Add CORS headers
        if origin:
            if "*" in self.allow_origins or origin in self.allow_origins:
                response.headers["Access-Control-Allow-Origin"] = origin
            elif self.allow_origins:
                response.headers["Access-Control-Allow-Origin"] = self.allow_origins[0]

        response.headers["Access-Control-Allow-Methods"] = ", ".join(self.allow_methods)
        response.headers["Access-Control-Allow-Headers"] = ", ".join(self.allow_headers)
        response.headers["Access-Control-Max-Age"] = str(self.max_age)

        if self.allow_credentials:
            response.headers["Access-Control-Allow-Credentials"] = "true"

        return response
