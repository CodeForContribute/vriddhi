"""
Tensor Portfolio - Health Check Middleware

Provides comprehensive health checks for all system dependencies
including database, Redis, external APIs, and internal services.
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional, Dict, Any, List, Callable

from fastapi import APIRouter, Response
from pydantic import BaseModel
import aiohttp

from tensor_portfolio.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


class HealthStatus(str, Enum):
    """Health check status values."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


class ComponentHealth(BaseModel):
    """Health status for a single component."""
    name: str
    status: HealthStatus
    latency_ms: Optional[float] = None
    message: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    last_check: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class SystemHealth(BaseModel):
    """Overall system health response."""
    status: HealthStatus
    version: str
    environment: str
    timestamp: datetime
    uptime_seconds: float
    components: List[ComponentHealth]


# Track startup time for uptime calculation
_startup_time = time.time()


async def check_postgres() -> ComponentHealth:
    """Check PostgreSQL database health."""
    start = time.time()
    try:
        # Import here to avoid circular imports
        from tensor_portfolio.db.session import async_session_maker

        async with async_session_maker() as session:
            result = await session.execute("SELECT 1")
            result.fetchone()

        latency = (time.time() - start) * 1000

        return ComponentHealth(
            name="postgres",
            status=HealthStatus.HEALTHY if latency < 100 else HealthStatus.DEGRADED,
            latency_ms=latency,
            message="Database connection successful",
        )
    except Exception as e:
        return ComponentHealth(
            name="postgres",
            status=HealthStatus.UNHEALTHY,
            latency_ms=(time.time() - start) * 1000,
            message=f"Database error: {str(e)}",
        )


async def check_redis() -> ComponentHealth:
    """Check Redis health."""
    start = time.time()
    try:
        import redis.asyncio as redis

        r = redis.from_url(settings.REDIS_URL)
        await r.ping()
        info = await r.info("memory")
        await r.close()

        latency = (time.time() - start) * 1000

        return ComponentHealth(
            name="redis",
            status=HealthStatus.HEALTHY if latency < 50 else HealthStatus.DEGRADED,
            latency_ms=latency,
            message="Redis connection successful",
            details={
                "used_memory_human": info.get("used_memory_human"),
                "connected_clients": info.get("connected_clients"),
            },
        )
    except Exception as e:
        return ComponentHealth(
            name="redis",
            status=HealthStatus.UNHEALTHY,
            latency_ms=(time.time() - start) * 1000,
            message=f"Redis error: {str(e)}",
        )


async def check_celery() -> ComponentHealth:
    """Check Celery worker health."""
    start = time.time()
    try:
        from tensor_portfolio.tasks.celery_app import celery_app

        # Get active workers
        inspect = celery_app.control.inspect()
        active = inspect.active()

        latency = (time.time() - start) * 1000

        if active:
            worker_count = len(active)
            return ComponentHealth(
                name="celery",
                status=HealthStatus.HEALTHY,
                latency_ms=latency,
                message=f"{worker_count} worker(s) active",
                details={"workers": list(active.keys())},
            )
        else:
            return ComponentHealth(
                name="celery",
                status=HealthStatus.UNHEALTHY,
                latency_ms=latency,
                message="No active workers found",
            )
    except Exception as e:
        return ComponentHealth(
            name="celery",
            status=HealthStatus.UNHEALTHY,
            latency_ms=(time.time() - start) * 1000,
            message=f"Celery error: {str(e)}",
        )


async def check_external_api(
    name: str,
    url: str,
    timeout: float = 5.0
) -> ComponentHealth:
    """Check external API health."""
    start = time.time()
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                latency = (time.time() - start) * 1000

                if response.status == 200:
                    return ComponentHealth(
                        name=name,
                        status=HealthStatus.HEALTHY,
                        latency_ms=latency,
                        message="API reachable",
                    )
                else:
                    return ComponentHealth(
                        name=name,
                        status=HealthStatus.DEGRADED,
                        latency_ms=latency,
                        message=f"API returned status {response.status}",
                    )
    except asyncio.TimeoutError:
        return ComponentHealth(
            name=name,
            status=HealthStatus.UNHEALTHY,
            latency_ms=(time.time() - start) * 1000,
            message="API timeout",
        )
    except Exception as e:
        return ComponentHealth(
            name=name,
            status=HealthStatus.UNHEALTHY,
            latency_ms=(time.time() - start) * 1000,
            message=f"API error: {str(e)}",
        )


async def check_disk_space() -> ComponentHealth:
    """Check available disk space."""
    try:
        import shutil

        total, used, free = shutil.disk_usage("/")
        usage_percent = (used / total) * 100

        if usage_percent > 90:
            status = HealthStatus.UNHEALTHY
            message = f"Disk usage critical: {usage_percent:.1f}%"
        elif usage_percent > 80:
            status = HealthStatus.DEGRADED
            message = f"Disk usage high: {usage_percent:.1f}%"
        else:
            status = HealthStatus.HEALTHY
            message = f"Disk usage normal: {usage_percent:.1f}%"

        return ComponentHealth(
            name="disk",
            status=status,
            message=message,
            details={
                "total_gb": round(total / (1024**3), 2),
                "used_gb": round(used / (1024**3), 2),
                "free_gb": round(free / (1024**3), 2),
                "usage_percent": round(usage_percent, 1),
            },
        )
    except Exception as e:
        return ComponentHealth(
            name="disk",
            status=HealthStatus.UNHEALTHY,
            message=f"Disk check error: {str(e)}",
        )


async def check_memory() -> ComponentHealth:
    """Check system memory usage."""
    try:
        import psutil

        memory = psutil.virtual_memory()
        usage_percent = memory.percent

        if usage_percent > 90:
            status = HealthStatus.UNHEALTHY
            message = f"Memory usage critical: {usage_percent:.1f}%"
        elif usage_percent > 80:
            status = HealthStatus.DEGRADED
            message = f"Memory usage high: {usage_percent:.1f}%"
        else:
            status = HealthStatus.HEALTHY
            message = f"Memory usage normal: {usage_percent:.1f}%"

        return ComponentHealth(
            name="memory",
            status=status,
            message=message,
            details={
                "total_gb": round(memory.total / (1024**3), 2),
                "available_gb": round(memory.available / (1024**3), 2),
                "usage_percent": round(usage_percent, 1),
            },
        )
    except Exception as e:
        return ComponentHealth(
            name="memory",
            status=HealthStatus.UNHEALTHY,
            message=f"Memory check error: {str(e)}",
        )


@router.get("/health", response_model=SystemHealth)
async def health_check(response: Response) -> SystemHealth:
    """
    Comprehensive health check endpoint.

    Returns health status of all system components.
    """
    # Run all health checks in parallel
    checks = await asyncio.gather(
        check_postgres(),
        check_redis(),
        check_celery(),
        check_disk_space(),
        check_memory(),
        return_exceptions=True,
    )

    # Handle any exceptions from checks
    components = []
    for check in checks:
        if isinstance(check, Exception):
            components.append(ComponentHealth(
                name="unknown",
                status=HealthStatus.UNHEALTHY,
                message=str(check),
            ))
        else:
            components.append(check)

    # Determine overall status
    if any(c.status == HealthStatus.UNHEALTHY for c in components):
        overall_status = HealthStatus.UNHEALTHY
        response.status_code = 503
    elif any(c.status == HealthStatus.DEGRADED for c in components):
        overall_status = HealthStatus.DEGRADED
        response.status_code = 200
    else:
        overall_status = HealthStatus.HEALTHY
        response.status_code = 200

    return SystemHealth(
        status=overall_status,
        version=settings.VERSION,
        environment=settings.ENVIRONMENT,
        timestamp=datetime.now(timezone.utc),
        uptime_seconds=time.time() - _startup_time,
        components=components,
    )


@router.get("/health/live")
async def liveness_probe() -> Dict[str, str]:
    """
    Kubernetes liveness probe.

    Returns 200 if the application is running.
    Used by Kubernetes to determine if the pod should be restarted.
    """
    return {"status": "alive"}


@router.get("/health/ready")
async def readiness_probe(response: Response) -> Dict[str, Any]:
    """
    Kubernetes readiness probe.

    Returns 200 if the application is ready to serve traffic.
    Checks critical dependencies (database, Redis).
    """
    # Check critical dependencies
    db_health = await check_postgres()
    redis_health = await check_redis()

    is_ready = (
        db_health.status != HealthStatus.UNHEALTHY and
        redis_health.status != HealthStatus.UNHEALTHY
    )

    if not is_ready:
        response.status_code = 503

    return {
        "status": "ready" if is_ready else "not_ready",
        "checks": {
            "database": db_health.status.value,
            "redis": redis_health.status.value,
        },
    }


@router.get("/health/startup")
async def startup_probe(response: Response) -> Dict[str, Any]:
    """
    Kubernetes startup probe.

    Returns 200 once the application has completed startup.
    Used by Kubernetes to know when to start liveness/readiness probes.
    """
    # Check if essential services are available
    try:
        db_health = await check_postgres()

        if db_health.status == HealthStatus.UNHEALTHY:
            response.status_code = 503
            return {"status": "starting", "message": "Waiting for database"}

        return {"status": "started", "uptime_seconds": time.time() - _startup_time}
    except Exception as e:
        response.status_code = 503
        return {"status": "starting", "message": str(e)}
