"""
FastAPI application entry point.

Creates and configures the main application with middleware,
routes, and exception handlers.
"""

import time
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from uuid import uuid4

import structlog
import uvicorn
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from tensor_portfolio import __version__
from tensor_portfolio.api.dependencies import get_engine, get_redis
from tensor_portfolio.api.middleware.rate_limit import RateLimitMiddleware
from tensor_portfolio.api.routes import (
    alerts,
    auth,
    brokers,
    imports,
    markets,
    mobile,
    notifications,
    optimization,
    portfolio,
    reports,
    risk,
    sync,
    tax,
    websocket,
)
from tensor_portfolio.config import settings

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application lifespan handler.

    Handles startup and shutdown events.
    """
    # Startup
    logger.info(
        "application_starting",
        version=__version__,
        environment=settings.environment,
    )

    # Initialize database connection pool
    # await init_db()

    # Initialize Redis connection
    # await init_redis()

    yield

    # Shutdown
    logger.info("application_shutting_down")

    # Close database connections
    # await close_db()

    # Close Redis connections
    # await close_redis()


def create_app() -> FastAPI:
    """
    Create and configure the FastAPI application.

    Returns:
        Configured FastAPI application
    """
    app = FastAPI(
        title=settings.app_name,
        description=(
            "Tensor Network Portfolio Optimization Platform for Indian Investors. "
            "Uses Matrix Product States (MPS) for advanced portfolio optimization "
            "with tax awareness and Indian market-specific constraints."
        ),
        version=__version__,
        docs_url="/docs" if settings.is_development else None,
        redoc_url="/redoc" if settings.is_development else None,
        openapi_url="/openapi.json" if settings.is_development else None,
        lifespan=lifespan,
    )

    # Configure CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.security.allowed_origins,
        allow_credentials=True,
        allow_methods=settings.security.allowed_methods,
        allow_headers=settings.security.allowed_headers,
    )

    # Add rate limiting middleware
    app.add_middleware(
        RateLimitMiddleware,
        requests_per_minute=settings.security.rate_limit_requests,
    )

    # Add request logging middleware
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        """Log all requests with timing and correlation ID."""
        correlation_id = request.headers.get("X-Correlation-ID", str(uuid4()))
        request.state.correlation_id = correlation_id

        start_time = time.time()

        # Bind correlation ID to logger
        structlog.contextvars.bind_contextvars(
            correlation_id=correlation_id,
            path=request.url.path,
            method=request.method,
        )

        try:
            response = await call_next(request)

            duration = time.time() - start_time

            logger.info(
                "request_completed",
                status_code=response.status_code,
                duration_ms=round(duration * 1000, 2),
            )

            # Add correlation ID to response headers
            response.headers["X-Correlation-ID"] = correlation_id

            return response

        except Exception as e:
            duration = time.time() - start_time
            logger.error(
                "request_failed",
                error=str(e),
                duration_ms=round(duration * 1000, 2),
            )
            raise

        finally:
            structlog.contextvars.unbind_contextvars("correlation_id", "path", "method")

    # Register exception handlers
    register_exception_handlers(app)

    # Register routers
    app.include_router(
        auth.router,
        prefix=f"/api/{settings.api_version}/auth",
        tags=["Authentication"],
    )
    app.include_router(
        portfolio.router,
        prefix=f"/api/{settings.api_version}/portfolio",
        tags=["Portfolio"],
    )
    app.include_router(
        optimization.router,
        prefix=f"/api/{settings.api_version}/optimize",
        tags=["Optimization"],
    )
    app.include_router(
        risk.router,
        prefix=f"/api/{settings.api_version}/risk",
        tags=["Risk Analytics"],
    )
    app.include_router(
        tax.router,
        prefix=f"/api/{settings.api_version}/tax",
        tags=["Tax"],
    )
    app.include_router(
        sync.router,
        prefix=f"/api/{settings.api_version}/sync",
        tags=["Sync"],
    )
    app.include_router(
        imports.router,
        prefix=f"/api/{settings.api_version}/import",
        tags=["Import"],
    )
    app.include_router(
        notifications.router,
        prefix=f"/api/{settings.api_version}/notifications",
        tags=["Notifications"],
    )
    app.include_router(
        mobile.router,
        prefix=f"/api/{settings.api_version}/mobile",
        tags=["Mobile"],
    )
    app.include_router(
        brokers.router,
        prefix=f"/api/{settings.api_version}",
        tags=["Brokers"],
    )
    app.include_router(
        reports.router,
        prefix=f"/api/{settings.api_version}/reports",
        tags=["Reports"],
    )
    app.include_router(
        websocket.router,
        prefix=f"/api/{settings.api_version}/ws",
        tags=["WebSocket"],
    )
    app.include_router(
        alerts.router,
        prefix=f"/api/{settings.api_version}/alerts",
        tags=["Alerts"],
    )
    app.include_router(
        markets.router,
        prefix=f"/api/{settings.api_version}/markets",
        tags=["Markets"],
    )

    return app


def register_exception_handlers(app: FastAPI) -> None:
    """Register custom exception handlers."""

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        """Handle validation errors with detailed messages."""
        errors = []
        for error in exc.errors():
            errors.append(
                {
                    "field": ".".join(str(loc) for loc in error["loc"]),
                    "message": error["msg"],
                    "type": error["type"],
                }
            )

        logger.warning(
            "validation_error",
            errors=errors,
        )

        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": "Validation Error",
                "detail": errors,
            },
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception):
        """Handle unexpected exceptions."""
        logger.error(
            "unhandled_exception",
            error=str(exc),
            error_type=type(exc).__name__,
        )

        # Don't expose internal errors in production
        if settings.is_production:
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "error": "Internal Server Error",
                    "detail": "An unexpected error occurred",
                },
            )
        else:
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "error": type(exc).__name__,
                    "detail": str(exc),
                },
            )


# Create the application instance
app = create_app()


# Health check endpoint
@app.get("/health", tags=["Health"])
async def health_check():
    """
    Health check endpoint.

    Returns basic application status for load balancers and monitoring.
    """
    return {
        "status": "healthy",
        "version": __version__,
        "environment": settings.environment,
    }


# Ready check endpoint
@app.get("/ready", tags=["Health"])
async def ready_check():
    """
    Readiness check endpoint.

    Verifies all dependencies (database, Redis) are accessible.
    """
    checks = {}

    # Check database connection
    try:
        engine = get_engine()
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as e:
        logger.warning("database_health_check_failed", error=str(e))
        checks["database"] = f"error: {type(e).__name__}"

    # Check Redis connection
    try:
        redis_client = await get_redis()
        await redis_client.ping()
        checks["redis"] = "ok"
    except Exception as e:
        logger.warning("redis_health_check_failed", error=str(e))
        checks["redis"] = f"error: {type(e).__name__}"

    all_ok = all(v == "ok" for v in checks.values())

    return JSONResponse(
        status_code=status.HTTP_200_OK if all_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "status": "ready" if all_ok else "not_ready",
            "checks": checks,
        },
    )


def run():
    """Run the application with uvicorn."""
    uvicorn.run(
        "tensor_portfolio.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.is_development,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    run()
