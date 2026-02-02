"""
Rate limiting middleware using sliding window algorithm.
"""

import time
from collections import defaultdict
from collections.abc import Callable

import structlog
from fastapi import Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

logger = structlog.get_logger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Rate limiting middleware using sliding window counter.

    Limits requests per client IP address within a time window.
    """

    def __init__(
        self,
        app,
        requests_per_minute: int = 100,
        optimization_requests_per_minute: int = 10,
    ):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.optimization_limit = optimization_requests_per_minute
        self.window_size = 60  # 1 minute window

        # In-memory store for rate limiting
        # In production, use Redis for distributed rate limiting
        self._request_counts: dict[str, list[float]] = defaultdict(list)

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP from request."""
        # Check for forwarded headers
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()

        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip

        # Fall back to direct connection
        if request.client:
            return request.client.host

        return "unknown"

    def _is_optimization_endpoint(self, path: str) -> bool:
        """Check if the path is an optimization endpoint."""
        optimization_paths = ["/optimize", "/optimization", "/backtest"]
        return any(opt_path in path for opt_path in optimization_paths)

    def _clean_old_requests(self, client_key: str, current_time: float) -> None:
        """Remove requests outside the current window."""
        cutoff = current_time - self.window_size
        self._request_counts[client_key] = [
            t for t in self._request_counts[client_key] if t > cutoff
        ]

    def _get_limit_for_path(self, path: str) -> int:
        """Get rate limit for a specific path."""
        if self._is_optimization_endpoint(path):
            return self.optimization_limit
        return self.requests_per_minute

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request with rate limiting."""
        # Skip rate limiting for health checks
        if request.url.path in ["/health", "/ready"]:
            return await call_next(request)

        client_ip = self._get_client_ip(request)
        current_time = time.time()
        path = request.url.path

        # Create client key (IP + path type for different limits)
        is_optimization = self._is_optimization_endpoint(path)
        client_key = f"{client_ip}:{'optimization' if is_optimization else 'general'}"

        # Clean old requests
        self._clean_old_requests(client_key, current_time)

        # Get applicable limit
        limit = self._get_limit_for_path(path)
        request_count = len(self._request_counts[client_key])

        if request_count >= limit:
            # Calculate retry after
            oldest_request = min(self._request_counts[client_key])
            retry_after = int(self.window_size - (current_time - oldest_request)) + 1

            logger.warning(
                "rate_limit_exceeded",
                client_ip=client_ip,
                path=path,
                limit=limit,
                count=request_count,
            )

            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error": "Rate Limit Exceeded",
                    "detail": f"Too many requests. Limit: {limit}/minute",
                    "retry_after": retry_after,
                },
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(int(current_time + retry_after)),
                },
            )

        # Record this request
        self._request_counts[client_key].append(current_time)

        # Process request
        response = await call_next(request)

        # Add rate limit headers
        remaining = limit - len(self._request_counts[client_key])
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(max(0, remaining))
        response.headers["X-RateLimit-Reset"] = str(int(current_time + self.window_size))

        return response
