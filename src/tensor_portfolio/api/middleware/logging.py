"""
Request Logging Middleware.

Provides structured logging for all API requests with timing,
correlation IDs, and error tracking.
"""

import time
import uuid
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
import structlog

logger = structlog.get_logger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Request Logging Middleware.

    Logs all incoming requests with:
    - Correlation ID for tracing
    - Request timing
    - Status codes
    - Error details
    - User context
    """

    # Paths to exclude from logging (health checks, etc.)
    EXCLUDE_PATHS = {
        "/health",
        "/ready",
        "/metrics",
    }

    # Headers to mask in logs
    SENSITIVE_HEADERS = {
        "authorization",
        "x-api-key",
        "cookie",
    }

    def __init__(self, app, include_request_body: bool = False):
        """
        Initialize logging middleware.

        Args:
            app: ASGI application
            include_request_body: Include request body in logs (careful with PII)
        """
        super().__init__(app)
        self.include_request_body = include_request_body

    async def dispatch(
        self,
        request: Request,
        call_next: Callable,
    ) -> Response:
        """
        Process request with logging.

        Args:
            request: Incoming request
            call_next: Next middleware/handler

        Returns:
            Response from downstream handler
        """
        # Skip excluded paths
        if request.url.path in self.EXCLUDE_PATHS:
            return await call_next(request)

        # Generate or extract correlation ID
        correlation_id = request.headers.get(
            "X-Request-ID",
            request.headers.get("X-Correlation-ID", str(uuid.uuid4())),
        )

        # Inject correlation ID into request state
        request.state.correlation_id = correlation_id

        # Bind correlation ID to logger context
        bound_logger = logger.bind(
            correlation_id=correlation_id,
            path=request.url.path,
            method=request.method,
        )

        # Extract client info
        client_ip = request.client.host if request.client else "unknown"
        user_agent = request.headers.get("user-agent", "unknown")

        # Start timing
        start_time = time.perf_counter()

        # Log request start
        bound_logger.info(
            "request_started",
            client_ip=client_ip,
            user_agent=user_agent[:100] if user_agent else None,
            query_params=dict(request.query_params) if request.query_params else None,
        )

        # Process request
        try:
            response = await call_next(request)
            duration_ms = (time.perf_counter() - start_time) * 1000

            # Get user context if available
            user_id = getattr(request.state, "user_id", None)

            # Log request completion
            log_method = bound_logger.info if response.status_code < 400 else bound_logger.warning
            log_method(
                "request_completed",
                status_code=response.status_code,
                duration_ms=round(duration_ms, 2),
                user_id=user_id,
            )

            # Add correlation ID to response headers
            response.headers["X-Request-ID"] = correlation_id
            response.headers["X-Response-Time"] = f"{duration_ms:.2f}ms"

            return response

        except Exception as e:
            duration_ms = (time.perf_counter() - start_time) * 1000

            # Log error
            bound_logger.error(
                "request_failed",
                duration_ms=round(duration_ms, 2),
                error_type=type(e).__name__,
                error_message=str(e),
                exc_info=True,
            )

            # Re-raise to let error handlers process
            raise

    def _mask_headers(self, headers: dict) -> dict:
        """Mask sensitive header values."""
        masked = {}
        for key, value in headers.items():
            if key.lower() in self.SENSITIVE_HEADERS:
                masked[key] = "[REDACTED]"
            else:
                masked[key] = value
        return masked


class MetricsMiddleware(BaseHTTPMiddleware):
    """
    Metrics Collection Middleware.

    Collects Prometheus-compatible metrics for:
    - Request counts
    - Response times
    - Error rates
    - Active connections
    """

    def __init__(self, app, metrics_registry=None):
        """
        Initialize metrics middleware.

        Args:
            app: ASGI application
            metrics_registry: Prometheus registry (optional)
        """
        super().__init__(app)
        self.registry = metrics_registry
        self._request_count = 0
        self._error_count = 0
        self._active_requests = 0

        # Initialize Prometheus metrics if available
        try:
            from prometheus_client import Counter, Histogram, Gauge

            self.request_counter = Counter(
                "http_requests_total",
                "Total HTTP requests",
                ["method", "path", "status"],
            )
            self.request_duration = Histogram(
                "http_request_duration_seconds",
                "HTTP request duration",
                ["method", "path"],
                buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
            )
            self.active_requests = Gauge(
                "http_active_requests",
                "Active HTTP requests",
            )
            self.prometheus_enabled = True
        except ImportError:
            self.prometheus_enabled = False

    async def dispatch(
        self,
        request: Request,
        call_next: Callable,
    ) -> Response:
        """Process request with metrics collection."""
        method = request.method
        path = self._normalize_path(request.url.path)

        # Track active requests
        self._active_requests += 1
        if self.prometheus_enabled:
            self.active_requests.inc()

        start_time = time.perf_counter()

        try:
            response = await call_next(request)
            duration = time.perf_counter() - start_time

            # Record metrics
            self._request_count += 1
            if self.prometheus_enabled:
                self.request_counter.labels(
                    method=method,
                    path=path,
                    status=response.status_code,
                ).inc()
                self.request_duration.labels(
                    method=method,
                    path=path,
                ).observe(duration)

            return response

        except Exception as e:
            self._error_count += 1
            if self.prometheus_enabled:
                self.request_counter.labels(
                    method=method,
                    path=path,
                    status=500,
                ).inc()
            raise

        finally:
            self._active_requests -= 1
            if self.prometheus_enabled:
                self.active_requests.dec()

    def _normalize_path(self, path: str) -> str:
        """
        Normalize path for metrics (replace IDs with placeholders).

        This prevents cardinality explosion from unique IDs.
        """
        import re

        # Replace UUIDs
        path = re.sub(
            r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
            "{id}",
            path,
            flags=re.IGNORECASE,
        )

        # Replace numeric IDs
        path = re.sub(r"/\d+(?=/|$)", "/{id}", path)

        return path

    def get_stats(self) -> dict:
        """Get current metrics stats."""
        return {
            "total_requests": self._request_count,
            "total_errors": self._error_count,
            "active_requests": self._active_requests,
            "error_rate": (
                self._error_count / self._request_count
                if self._request_count > 0
                else 0
            ),
        }


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Security Headers Middleware.

    Adds security-related HTTP headers to all responses.
    """

    def __init__(self, app, content_security_policy: str = None):
        """
        Initialize security headers middleware.

        Args:
            app: ASGI application
            content_security_policy: Custom CSP header
        """
        super().__init__(app)
        self.csp = content_security_policy or "default-src 'self'"

    async def dispatch(
        self,
        request: Request,
        call_next: Callable,
    ) -> Response:
        """Add security headers to response."""
        response = await call_next(request)

        # Security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = self.csp

        # HSTS (only in production)
        # response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        return response
