"""
FastAPI application for Vriddhi.

Provides REST API endpoints for portfolio management, optimization,
risk analysis, and tax calculations.
"""

from vriddhi.api.main import app, create_app

__all__ = ["app", "create_app"]
