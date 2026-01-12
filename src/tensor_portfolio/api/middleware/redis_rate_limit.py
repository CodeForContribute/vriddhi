"""
Distributed rate limiting middleware using Redis.

Uses sliding window algorithm with Redis for production-scale rate limiting.
Supports multiple rate limit tiers based on endpoint type.
"""

import time
from typing import Callable

import structlog
from fastapi import Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

try:
    import redis.asyncio as redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

from tensor_portfolio.config import get_settings

logger = structlog.get_logger(__name__)


class RedisRateLimitMiddleware(BaseHTTPMiddleware):
    """
    Production-ready rate limiting middleware using Redis.

    Features:
    - Distributed rate limiting across multiple instances
    - Sliding window algorithm for smooth rate limiting
    - Different limits for different endpoint types
    - Automatic fallback to in-memory when Redis unavailable
    """

    # Rate limit tiers
    TIER_GENERAL = "general"
    TIER_OPTIMIZATION = "optimization"
    TIER_AUTH = "auth"
    TIER_EXPORT = "export"

    def __init__(
        self,
        app,
        redis_url: str | None = None,
        general_limit: int = 100,
        optimization_limit: int = 10,
        auth_limit: int = 20,
        export_limit: int = 5,
        window_seconds: int = 60,
    ):
        super().__init__(app)

        settings = get_settings()
        self.redis_url = redis_url or settings.redis.url
        self.window_seconds = window_seconds

        # Rate limits per tier (requests per window)
        self.limits = {
            self.TIER_GENERAL: general_limit,
            self.TIER_OPTIMIZATION: optimization_limit,
            self.TIER_AUTH: auth_limit,
            self.TIER_EXPORT: export_limit,
        }

        # Redis client (lazy initialization)
        self._redis_client: redis.Redis | None = None
        self._redis_available: bool | None = None

        # Fallback in-memory storage
        self._fallback_storage: dict[str, list[float]] = {}

    async def _get_redis_client(self) -> redis.Redis | None:
        """Get or create Redis client."""
        if not REDIS_AVAILABLE:
            return None

        if self._redis_client is None:
            try:
                self._redis_client = redis.from_url(
                    self.redis_url,
                    encoding="utf-8",
                    decode_responses=True,
                )
                # Test connection
                await self._redis_client.ping()
                self._redis_available = True
                logger.info("redis_rate_limit_connected", url=self.redis_url)
            except Exception as e:
                logger.warning("redis_rate_limit_fallback", error=str(e))
                self._redis_available = False
                return None

        return self._redis_client if self._redis_available else None

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP from request."""
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()

        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip

        if request.client:
            return request.client.host

        return "unknown"

    def _get_tier(self, path: str, method: str) -> str:
        """Determine rate limit tier for the request."""
        path_lower = path.lower()

        # Auth endpoints - stricter limits
        if "/auth/" in path_lower:
            return self.TIER_AUTH

        # Optimization endpoints - CPU intensive
        if any(p in path_lower for p in ["/optimize", "/backtest", "/frontier"]):
            return self.TIER_OPTIMIZATION

        # Export endpoints - resource intensive
        if any(p in path_lower for p in ["/export", "/download", "/schedule-cg"]):
            return self.TIER_EXPORT

        return self.TIER_GENERAL

    async def _check_rate_limit_redis(
        self, key: str, limit: int, window: int
    ) -> tuple[bool, int, int]:
        """
        Check rate limit using Redis sliding window.

        Returns: (allowed, remaining, retry_after)
        """
        client = await self._get_redis_client()
        if client is None:
            return await self._check_rate_limit_memory(key, limit, window)

        try:
            current_time = time.time()
            window_start = current_time - window

            # Use Redis pipeline for atomic operations
            pipe = client.pipeline()

            # Remove old entries
            pipe.zremrangebyscore(key, 0, window_start)

            # Count current entries
            pipe.zcard(key)

            # Add current request
            pipe.zadd(key, {str(current_time): current_time})

            # Set expiry on key
            pipe.expire(key, window + 1)

            results = await pipe.execute()
            current_count = results[1]

            if current_count >= limit:
                # Get oldest request to calculate retry_after
                oldest = await client.zrange(key, 0, 0, withscores=True)
                if oldest:
                    retry_after = int(window - (current_time - oldest[0][1])) + 1
                else:
                    retry_after = window

                return False, 0, retry_after

            remaining = limit - current_count - 1
            return True, max(0, remaining), 0

        except Exception as e:
            logger.warning("redis_rate_limit_error", error=str(e))
            return await self._check_rate_limit_memory(key, limit, window)

    async def _check_rate_limit_memory(
        self, key: str, limit: int, window: int
    ) -> tuple[bool, int, int]:
        """Fallback in-memory rate limiting."""
        current_time = time.time()
        window_start = current_time - window

        # Clean old entries
        if key in self._fallback_storage:
            self._fallback_storage[key] = [
                t for t in self._fallback_storage[key] if t > window_start
            ]
        else:
            self._fallback_storage[key] = []

        current_count = len(self._fallback_storage[key])

        if current_count >= limit:
            oldest = min(self._fallback_storage[key]) if self._fallback_storage[key] else current_time
            retry_after = int(window - (current_time - oldest)) + 1
            return False, 0, retry_after

        self._fallback_storage[key].append(current_time)
        remaining = limit - current_count - 1
        return True, max(0, remaining), 0

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request with rate limiting."""
        path = request.url.path

        # Skip rate limiting for health checks and metrics
        skip_paths = ["/health", "/ready", "/metrics", "/docs", "/redoc", "/openapi.json"]
        if any(path.startswith(p) for p in skip_paths):
            return await call_next(request)

        client_ip = self._get_client_ip(request)
        tier = self._get_tier(path, request.method)
        limit = self.limits[tier]

        # Create unique key for this client + tier
        key = f"rate_limit:{tier}:{client_ip}"

        allowed, remaining, retry_after = await self._check_rate_limit_redis(
            key, limit, self.window_seconds
        )

        if not allowed:
            logger.warning(
                "rate_limit_exceeded",
                client_ip=client_ip,
                path=path,
                tier=tier,
                limit=limit,
            )

            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error": "Rate Limit Exceeded",
                    "detail": f"Too many requests. Limit: {limit} requests per minute for {tier} endpoints.",
                    "retry_after": retry_after,
                },
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(int(time.time() + retry_after)),
                    "X-RateLimit-Tier": tier,
                },
            )

        # Process request
        response = await call_next(request)

        # Add rate limit headers
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Reset"] = str(int(time.time() + self.window_seconds))
        response.headers["X-RateLimit-Tier"] = tier

        return response
