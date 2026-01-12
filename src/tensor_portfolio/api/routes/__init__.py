"""
API Routes.

FastAPI route definitions for all API endpoints.
"""

from tensor_portfolio.api.routes.brokers import router as brokers_router
from tensor_portfolio.api.routes.sync import router as sync_router
from tensor_portfolio.api.routes.imports import router as imports_router
from tensor_portfolio.api.routes.notifications import router as notifications_router

__all__ = [
    "brokers_router",
    "sync_router",
    "imports_router",
    "notifications_router",
]
