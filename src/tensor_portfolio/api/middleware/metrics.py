"""
Prometheus metrics middleware for FastAPI.

Exposes application metrics for monitoring and alerting.
Includes both standard HTTP metrics and custom business metrics.
"""

import time
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

try:
    from prometheus_client import (
        Counter,
        Histogram,
        Gauge,
        Info,
        CollectorRegistry,
        generate_latest,
        CONTENT_TYPE_LATEST,
        multiprocess,
    )
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False

import structlog

logger = structlog.get_logger(__name__)


# Create a custom registry for multi-process environments
if PROMETHEUS_AVAILABLE:
    # Check if running in multiprocess mode
    import os
    if 'prometheus_multiproc_dir' in os.environ:
        registry = CollectorRegistry()
        multiprocess.MultiProcessCollector(registry)
    else:
        registry = CollectorRegistry(auto_describe=True)

    # ==========================================================================
    # HTTP Metrics
    # ==========================================================================
    HTTP_REQUESTS_TOTAL = Counter(
        'http_requests_total',
        'Total number of HTTP requests',
        ['method', 'endpoint', 'status_code'],
        registry=registry,
    )

    HTTP_REQUEST_DURATION_SECONDS = Histogram(
        'http_request_duration_seconds',
        'HTTP request duration in seconds',
        ['method', 'endpoint'],
        buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
        registry=registry,
    )

    HTTP_REQUESTS_IN_PROGRESS = Gauge(
        'http_requests_in_progress',
        'Number of HTTP requests currently in progress',
        ['method', 'endpoint'],
        registry=registry,
    )

    HTTP_REQUEST_SIZE_BYTES = Histogram(
        'http_request_size_bytes',
        'HTTP request size in bytes',
        ['method', 'endpoint'],
        buckets=(100, 500, 1000, 5000, 10000, 50000, 100000, 500000),
        registry=registry,
    )

    HTTP_RESPONSE_SIZE_BYTES = Histogram(
        'http_response_size_bytes',
        'HTTP response size in bytes',
        ['method', 'endpoint'],
        buckets=(100, 500, 1000, 5000, 10000, 50000, 100000, 500000, 1000000),
        registry=registry,
    )

    # ==========================================================================
    # Business Metrics
    # ==========================================================================
    OPTIMIZATIONS_TOTAL = Counter(
        'optimizations_total',
        'Total number of portfolio optimizations',
        ['method', 'status'],
        registry=registry,
    )

    OPTIMIZATION_DURATION_SECONDS = Histogram(
        'optimization_duration_seconds',
        'Portfolio optimization duration in seconds',
        ['method'],
        buckets=(1, 5, 10, 30, 60, 120, 300, 600),
        registry=registry,
    )

    TRADES_EXECUTED_TOTAL = Counter(
        'trades_executed_total',
        'Total number of trades executed',
        ['broker', 'order_type', 'status'],
        registry=registry,
    )

    PORTFOLIO_VALUE_RUPEES = Gauge(
        'portfolio_value_rupees',
        'Current portfolio value in INR',
        ['portfolio_id'],
        registry=registry,
    )

    ACTIVE_USERS = Gauge(
        'active_users',
        'Number of active users',
        ['period'],
        registry=registry,
    )

    TAX_HARVESTING_OPPORTUNITIES = Gauge(
        'tax_harvesting_opportunities',
        'Number of tax loss harvesting opportunities',
        ['portfolio_id'],
        registry=registry,
    )

    BROKER_API_CALLS_TOTAL = Counter(
        'broker_api_calls_total',
        'Total number of broker API calls',
        ['broker', 'endpoint', 'status'],
        registry=registry,
    )

    BROKER_API_LATENCY_SECONDS = Histogram(
        'broker_api_latency_seconds',
        'Broker API call latency in seconds',
        ['broker', 'endpoint'],
        buckets=(0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
        registry=registry,
    )

    DATA_SYNC_DURATION_SECONDS = Histogram(
        'data_sync_duration_seconds',
        'Data synchronization duration in seconds',
        ['source'],
        buckets=(1, 5, 10, 30, 60, 120, 300),
        registry=registry,
    )

    CELERY_TASKS_TOTAL = Counter(
        'celery_tasks_total',
        'Total number of Celery tasks',
        ['task_name', 'status'],
        registry=registry,
    )

    CELERY_TASK_DURATION_SECONDS = Histogram(
        'celery_task_duration_seconds',
        'Celery task duration in seconds',
        ['task_name'],
        buckets=(0.1, 0.5, 1, 5, 10, 30, 60, 300),
        registry=registry,
    )

    # Application info
    APP_INFO = Info(
        'tensor_portfolio',
        'Application information',
        registry=registry,
    )


def normalize_path(path: str) -> str:
    """Normalize path for metrics labels to avoid cardinality explosion."""
    # Replace UUIDs and numeric IDs with placeholders
    import re

    # Replace UUIDs
    path = re.sub(
        r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}',
        '{id}',
        path
    )

    # Replace numeric IDs
    path = re.sub(r'/\d+(?=/|$)', '/{id}', path)

    return path


class PrometheusMiddleware(BaseHTTPMiddleware):
    """
    Middleware to collect Prometheus metrics for HTTP requests.

    Tracks request count, duration, and size metrics.
    """

    def __init__(self, app, app_name: str = "tensor_portfolio"):
        super().__init__(app)
        self.app_name = app_name

        if PROMETHEUS_AVAILABLE:
            # Set application info
            from tensor_portfolio.config import get_settings
            settings = get_settings()
            APP_INFO.info({
                'version': settings.api_version,
                'environment': settings.environment,
            })

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if not PROMETHEUS_AVAILABLE:
            return await call_next(request)

        # Skip metrics endpoint itself
        if request.url.path == "/metrics":
            return await call_next(request)

        method = request.method
        path = normalize_path(request.url.path)

        # Track requests in progress
        HTTP_REQUESTS_IN_PROGRESS.labels(method=method, endpoint=path).inc()

        # Track request size
        content_length = request.headers.get('content-length')
        if content_length:
            HTTP_REQUEST_SIZE_BYTES.labels(method=method, endpoint=path).observe(
                int(content_length)
            )

        # Time the request
        start_time = time.perf_counter()

        try:
            response = await call_next(request)

            # Record metrics
            duration = time.perf_counter() - start_time
            status_code = str(response.status_code)

            HTTP_REQUESTS_TOTAL.labels(
                method=method,
                endpoint=path,
                status_code=status_code
            ).inc()

            HTTP_REQUEST_DURATION_SECONDS.labels(
                method=method,
                endpoint=path
            ).observe(duration)

            # Track response size
            response_size = response.headers.get('content-length')
            if response_size:
                HTTP_RESPONSE_SIZE_BYTES.labels(method=method, endpoint=path).observe(
                    int(response_size)
                )

            return response

        except Exception as e:
            # Record error
            HTTP_REQUESTS_TOTAL.labels(
                method=method,
                endpoint=path,
                status_code="500"
            ).inc()
            raise

        finally:
            HTTP_REQUESTS_IN_PROGRESS.labels(method=method, endpoint=path).dec()


def get_metrics() -> bytes:
    """Generate Prometheus metrics output."""
    if not PROMETHEUS_AVAILABLE:
        return b"# Prometheus client not installed\n"

    return generate_latest(registry)


def get_metrics_content_type() -> str:
    """Get the content type for Prometheus metrics."""
    if not PROMETHEUS_AVAILABLE:
        return "text/plain"
    return CONTENT_TYPE_LATEST


# ==========================================================================
# Metric Recording Functions
# ==========================================================================

def record_optimization(method: str, status: str, duration: float):
    """Record an optimization job."""
    if PROMETHEUS_AVAILABLE:
        OPTIMIZATIONS_TOTAL.labels(method=method, status=status).inc()
        OPTIMIZATION_DURATION_SECONDS.labels(method=method).observe(duration)


def record_trade(broker: str, order_type: str, status: str):
    """Record a trade execution."""
    if PROMETHEUS_AVAILABLE:
        TRADES_EXECUTED_TOTAL.labels(
            broker=broker,
            order_type=order_type,
            status=status
        ).inc()


def set_portfolio_value(portfolio_id: str, value: float):
    """Set current portfolio value."""
    if PROMETHEUS_AVAILABLE:
        PORTFOLIO_VALUE_RUPEES.labels(portfolio_id=portfolio_id).set(value)


def record_broker_api_call(broker: str, endpoint: str, status: str, duration: float):
    """Record a broker API call."""
    if PROMETHEUS_AVAILABLE:
        BROKER_API_CALLS_TOTAL.labels(
            broker=broker,
            endpoint=endpoint,
            status=status
        ).inc()
        BROKER_API_LATENCY_SECONDS.labels(
            broker=broker,
            endpoint=endpoint
        ).observe(duration)


def record_celery_task(task_name: str, status: str, duration: float):
    """Record a Celery task execution."""
    if PROMETHEUS_AVAILABLE:
        CELERY_TASKS_TOTAL.labels(task_name=task_name, status=status).inc()
        CELERY_TASK_DURATION_SECONDS.labels(task_name=task_name).observe(duration)


def set_active_users(period: str, count: int):
    """Set active user count."""
    if PROMETHEUS_AVAILABLE:
        ACTIVE_USERS.labels(period=period).set(count)
