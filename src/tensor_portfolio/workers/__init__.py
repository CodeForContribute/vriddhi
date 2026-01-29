"""
Background Workers.

Celery-based background task processing for:
- Portfolio optimization
- Data synchronization
- Report generation
"""

from tensor_portfolio.workers.celery_app import celery_app
from tensor_portfolio.workers.data_sync import sync_fii_dii, sync_nav, sync_prices
from tensor_portfolio.workers.optimization import run_backtest, run_optimization

__all__ = [
    "celery_app",
    "run_optimization",
    "run_backtest",
    "sync_prices",
    "sync_nav",
    "sync_fii_dii",
]
