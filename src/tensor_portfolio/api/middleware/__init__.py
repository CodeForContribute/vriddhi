"""
API Middleware.

Custom middleware for authentication, logging, rate limiting, security, etc.
"""

from tensor_portfolio.api.middleware.auth import JWTMiddleware
from tensor_portfolio.api.middleware.logging import RequestLoggingMiddleware
from tensor_portfolio.api.middleware.rate_limit import RateLimitMiddleware
from tensor_portfolio.api.middleware.redis_rate_limit import RedisRateLimitMiddleware
from tensor_portfolio.api.middleware.security import (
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
