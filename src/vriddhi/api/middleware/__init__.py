"""
API Middleware.

Custom middleware for authentication, logging, rate limiting, security, etc.
"""

from vriddhi.api.middleware.auth import JWTMiddleware
from vriddhi.api.middleware.logging import RequestLoggingMiddleware
from vriddhi.api.middleware.rate_limit import RateLimitMiddleware
from vriddhi.api.middleware.redis_rate_limit import RedisRateLimitMiddleware
from vriddhi.api.middleware.security import (
    SecureCookieMiddleware,
    SecurityHeadersMiddleware,
)

__all__ = [
    "JWTMiddleware",
    "RequestLoggingMiddleware",
    "RateLimitMiddleware",
    "RedisRateLimitMiddleware",
    "SecurityHeadersMiddleware",
    "SecureCookieMiddleware",
]
