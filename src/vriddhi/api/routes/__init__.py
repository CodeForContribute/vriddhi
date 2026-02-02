"""
API Routes.

FastAPI route definitions for all API endpoints.
"""

from vriddhi.api.routes.brokers import router as brokers_router
from vriddhi.api.routes.imports import router as imports_router
from vriddhi.api.routes.notifications import router as notifications_router
from vriddhi.api.routes.sync import router as sync_router

__all__ = [
    "brokers_router",
    "sync_router",
    "imports_router",
    "notifications_router",
]
