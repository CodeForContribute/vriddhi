"""
FastAPI application for Tensor Portfolio.

Provides REST API endpoints for portfolio management, optimization,
risk analysis, and tax calculations.
"""

from tensor_portfolio.api.main import app, create_app

__all__ = ["app", "create_app"]
