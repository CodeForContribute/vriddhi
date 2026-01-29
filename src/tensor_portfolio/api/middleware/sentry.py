"""
Tensor Portfolio - Sentry Error Tracking Integration

Provides comprehensive error tracking, performance monitoring,
and release tracking for production environments.
"""

import logging
from collections.abc import Callable
from functools import wraps
from typing import Any

import sentry_sdk
from sentry_sdk.integrations.celery import CeleryIntegration
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.integrations.redis import RedisIntegration
from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from tensor_portfolio.config import settings

logger = logging.getLogger(__name__)


def init_sentry() -> None:
    """Initialize Sentry SDK with all integrations."""

    if not settings.SENTRY_DSN:
        logger.warning("Sentry DSN not configured, error tracking disabled")
        return

    # Configure logging integration
    logging_integration = LoggingIntegration(
        level=logging.INFO,  # Capture INFO and above as breadcrumbs
        event_level=logging.ERROR,  # Send ERROR and above as events
    )

    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        environment=settings.ENVIRONMENT,
        release=f"tensor-portfolio@{settings.VERSION}",
        # Performance monitoring
        traces_sample_rate=0.1 if settings.ENVIRONMENT == "production" else 1.0,
        profiles_sample_rate=0.1 if settings.ENVIRONMENT == "production" else 1.0,
        # Integrations
        integrations=[
            FastApiIntegration(transaction_style="endpoint"),
            SqlalchemyIntegration(),
            RedisIntegration(),
            CeleryIntegration(),
            logging_integration,
        ],
        # Data scrubbing
        send_default_pii=False,
        # Before send hook for filtering
        before_send=before_send_filter,
        before_send_transaction=before_send_transaction_filter,
        # Attach stack traces to pure logging events
        attach_stacktrace=True,
        # Enable request data
        request_bodies="medium",
        # Maximum breadcrumbs
        max_breadcrumbs=50,
    )

    logger.info(f"Sentry initialized for environment: {settings.ENVIRONMENT}")


def before_send_filter(event: dict, hint: dict) -> dict | None:
    """Filter events before sending to Sentry."""

    # Don't send events for expected errors
    if "exc_info" in hint:
        exc_type, exc_value, tb = hint["exc_info"]

        # Skip common expected errors
        if exc_type.__name__ in [
            "HTTPException",  # Expected HTTP errors
            "ValidationError",  # Request validation errors
            "RateLimitExceeded",  # Rate limiting
        ]:
            # Only send if it's a server error (5xx)
            if hasattr(exc_value, "status_code") and exc_value.status_code < 500:
                return None

    # Scrub sensitive data from request
    if "request" in event:
        request_data = event["request"]

        # Remove sensitive headers
        if "headers" in request_data:
            sensitive_headers = ["authorization", "x-api-key", "cookie", "x-csrf-token"]
            request_data["headers"] = {
                k: "[Filtered]" if k.lower() in sensitive_headers else v
                for k, v in request_data.get("headers", {}).items()
            }

        # Scrub sensitive body fields
        if "data" in request_data and isinstance(request_data["data"], dict):
            sensitive_fields = ["password", "token", "secret", "api_key", "credit_card"]
            for field in sensitive_fields:
                if field in request_data["data"]:
                    request_data["data"][field] = "[Filtered]"

    # Add custom tags
    event.setdefault("tags", {})
    event["tags"]["service"] = "tensor-portfolio-api"

    return event


def before_send_transaction_filter(event: dict, hint: dict) -> dict | None:
    """Filter transactions before sending to Sentry."""

    # Skip health check endpoints from performance monitoring
    transaction_name = event.get("transaction", "")
    if any(path in transaction_name for path in ["/health", "/metrics", "/ready", "/live"]):
        return None

    return event


class SentryMiddleware(BaseHTTPMiddleware):
    """Middleware to enrich Sentry context with request information."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Set user context if authenticated
        user = getattr(request.state, "user", None)
        if user:
            sentry_sdk.set_user(
                {
                    "id": str(user.id),
                    "email": user.email,
                    "username": user.email,
                }
            )

        # Set request context
        with sentry_sdk.configure_scope() as scope:
            scope.set_tag("request_id", getattr(request.state, "request_id", "unknown"))
            scope.set_tag("endpoint", request.url.path)
            scope.set_tag("method", request.method)

            # Add request as breadcrumb
            scope.add_breadcrumb(
                category="http",
                message=f"{request.method} {request.url.path}",
                level="info",
            )

        try:
            response = await call_next(request)

            # Track response status
            with sentry_sdk.configure_scope() as scope:
                scope.set_tag("status_code", response.status_code)

            return response

        except Exception as e:
            # Capture exception with full context
            sentry_sdk.capture_exception(e)
            raise


def capture_message(message: str, level: str = "info", **extra) -> None:
    """Capture a message to Sentry with optional extra context."""
    with sentry_sdk.push_scope() as scope:
        for key, value in extra.items():
            scope.set_extra(key, value)
        sentry_sdk.capture_message(message, level=level)


def capture_exception(exception: Exception, **extra) -> None:
    """Capture an exception to Sentry with optional extra context."""
    with sentry_sdk.push_scope() as scope:
        for key, value in extra.items():
            scope.set_extra(key, value)
        sentry_sdk.capture_exception(exception)


def track_optimization(func: Callable) -> Callable:
    """Decorator to track optimization operations in Sentry."""

    @wraps(func)
    async def wrapper(*args, **kwargs) -> Any:
        with sentry_sdk.start_span(op="optimization", description=func.__name__) as span:
            # Add optimization parameters as span data
            span.set_data("args_count", len(args))
            span.set_data("kwargs", list(kwargs.keys()))

            try:
                result = await func(*args, **kwargs)
                span.set_status("ok")
                return result
            except Exception as e:
                span.set_status("internal_error")
                sentry_sdk.capture_exception(e)
                raise

    return wrapper


def track_trade_execution(func: Callable) -> Callable:
    """Decorator to track trade execution in Sentry."""

    @wraps(func)
    async def wrapper(*args, **kwargs) -> Any:
        with sentry_sdk.start_span(op="trade", description=func.__name__) as span:
            # Add trade context
            if "order" in kwargs:
                order = kwargs["order"]
                span.set_data("symbol", getattr(order, "symbol", "unknown"))
                span.set_data("quantity", getattr(order, "quantity", 0))
                span.set_data("order_type", getattr(order, "order_type", "unknown"))

            try:
                result = await func(*args, **kwargs)
                span.set_status("ok")

                # Add breadcrumb for successful trade
                sentry_sdk.add_breadcrumb(
                    category="trade",
                    message=f"Trade executed: {func.__name__}",
                    level="info",
                )

                return result
            except Exception as e:
                span.set_status("internal_error")
                sentry_sdk.capture_exception(e)
                raise

    return wrapper


# Performance monitoring utilities
def start_transaction(name: str, op: str = "task") -> Any:
    """Start a Sentry transaction for performance monitoring."""
    return sentry_sdk.start_transaction(name=name, op=op)


def set_transaction_name(name: str) -> None:
    """Set the current transaction name."""
    scope = sentry_sdk.get_current_scope()
    if scope.transaction:
        scope.transaction.name = name
