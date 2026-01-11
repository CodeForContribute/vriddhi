"""
API Routes.

FastAPI route definitions for all API endpoints.
"""

from tensor_portfolio.api.routes.brokers import router as brokers_router

__all__ = [
    "brokers_router",
]
