"""
Sync feature schemas.

Pydantic models for sync API requests and responses.
"""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class SyncStatus(str, Enum):
    """Sync operation status."""

    IDLE = "idle"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"


class SyncType(str, Enum):
    """Types of sync operations."""

    PRICES = "prices"
    CORPORATE_ACTIONS = "corporate_actions"
    VALUATIONS = "valuations"
    FULL = "full"


class PriceSyncResult(BaseModel):
    """Result of syncing prices for a single security."""

    security_id: str
    symbol: str
    previous_price: Optional[Decimal] = None
    current_price: Decimal
    price_change: Optional[Decimal] = None
    price_change_pct: Optional[Decimal] = None
    last_updated: datetime
    status: str = "success"
    error: Optional[str] = None


class HoldingValuation(BaseModel):
    """Valuation data for a single holding."""

    holding_id: str
    security_id: str
    symbol: str
    name: Optional[str] = None
    quantity: Decimal
    average_cost: Decimal
    current_price: Decimal
    current_value: Decimal
    cost_basis: Decimal
    unrealized_gain: Decimal
    unrealized_gain_pct: Decimal
    day_change: Optional[Decimal] = None
    day_change_pct: Optional[Decimal] = None


class CorporateActionSync(BaseModel):
    """Synced corporate action data."""

    action_id: str
    security_id: str
    symbol: str
    action_type: str  # dividend, split, bonus
    ex_date: datetime
    record_date: Optional[datetime] = None
    details: dict = Field(default_factory=dict)
    is_new: bool = False


class PortfolioValuationSummary(BaseModel):
    """Summary of portfolio valuation after sync."""

    portfolio_id: str
    total_value: Decimal
    total_cost_basis: Decimal
    total_unrealized_gain: Decimal
    total_unrealized_gain_pct: Decimal
    day_change: Decimal
    day_change_pct: Decimal
    holdings_count: int
    last_synced: datetime


class SyncTriggerRequest(BaseModel):
    """Request to trigger a sync operation."""

    portfolio_id: str
    sync_type: SyncType = SyncType.FULL
    force_refresh: bool = Field(
        default=False,
        description="Force refresh even if recently synced"
    )


class SyncProgressResponse(BaseModel):
    """Response showing sync progress."""

    sync_id: str
    portfolio_id: str
    sync_type: SyncType
    status: SyncStatus
    progress_pct: int = Field(ge=0, le=100)
    current_step: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None


class SyncResultResponse(BaseModel):
    """Complete sync result response."""

    sync_id: str
    portfolio_id: str
    sync_type: SyncType
    status: SyncStatus
    started_at: datetime
    completed_at: datetime
    duration_seconds: Decimal

    # Price sync results
    prices_synced: int = 0
    prices_failed: int = 0
    price_results: list[PriceSyncResult] = Field(default_factory=list)

    # Valuation results
    valuation_summary: Optional[PortfolioValuationSummary] = None
    holding_valuations: list[HoldingValuation] = Field(default_factory=list)

    # Corporate actions
    corporate_actions_found: int = 0
    corporate_actions: list[CorporateActionSync] = Field(default_factory=list)

    # Errors
    errors: list[str] = Field(default_factory=list)


class SyncStatusResponse(BaseModel):
    """Response for sync status check."""

    portfolio_id: str
    last_sync_time: Optional[datetime] = None
    last_sync_status: SyncStatus = SyncStatus.IDLE
    last_sync_type: Optional[SyncType] = None
    current_sync: Optional[SyncProgressResponse] = None
    next_scheduled_sync: Optional[datetime] = None

    # Quick stats from last sync
    total_value: Optional[Decimal] = None
    total_unrealized_gain: Optional[Decimal] = None
    holdings_count: int = 0


class SyncHistoryItem(BaseModel):
    """Single item in sync history."""

    sync_id: str
    sync_type: SyncType
    status: SyncStatus
    started_at: datetime
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[Decimal] = None
    prices_synced: int = 0
    errors_count: int = 0


class SyncHistoryResponse(BaseModel):
    """Response for sync history."""

    portfolio_id: str
    history: list[SyncHistoryItem] = Field(default_factory=list)
    total_count: int = 0
