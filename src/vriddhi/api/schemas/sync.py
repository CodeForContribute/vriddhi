"""
Sync feature schemas.

Pydantic models for sync API requests and responses.
"""

from datetime import datetime
from decimal import Decimal
from enum import Enum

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
    previous_price: Decimal | None = None
    current_price: Decimal
    price_change: Decimal | None = None
    price_change_pct: Decimal | None = None
    last_updated: datetime
    status: str = "success"
    error: str | None = None


class HoldingValuation(BaseModel):
    """Valuation data for a single holding."""

    holding_id: str
    security_id: str
    symbol: str
    name: str | None = None
    quantity: Decimal
    average_cost: Decimal
    current_price: Decimal
    current_value: Decimal
    cost_basis: Decimal
    unrealized_gain: Decimal
    unrealized_gain_pct: Decimal
    day_change: Decimal | None = None
    day_change_pct: Decimal | None = None


class CorporateActionSync(BaseModel):
    """Synced corporate action data."""

    action_id: str | None = None
    security_id: str | None = None
    symbol: str
    action_type: str  # dividend, split, bonus, rights, buyback, merger, demerger
    ex_date: datetime | None = None
    record_date: datetime | None = None
    ratio: str | None = None  # For splits/bonuses (e.g., "5:1", "1:2")
    amount: Decimal | None = None  # For dividends
    description: str | None = None
    details: dict = Field(default_factory=dict)
    is_new: bool = False
    is_processed: bool = False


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
    force_refresh: bool = Field(default=False, description="Force refresh even if recently synced")


class SyncProgressResponse(BaseModel):
    """Response showing sync progress."""

    sync_id: str
    portfolio_id: str
    sync_type: SyncType
    status: SyncStatus
    progress_pct: int = Field(ge=0, le=100)
    current_step: str
    started_at: datetime
    completed_at: datetime | None = None
    error_message: str | None = None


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
    valuation_summary: PortfolioValuationSummary | None = None
    holding_valuations: list[HoldingValuation] = Field(default_factory=list)

    # Corporate actions
    corporate_actions_found: int = 0
    corporate_actions: list[CorporateActionSync] = Field(default_factory=list)

    # Errors
    errors: list[str] = Field(default_factory=list)


class SyncStatusResponse(BaseModel):
    """Response for sync status check."""

    portfolio_id: str
    last_sync_time: datetime | None = None
    last_sync_status: SyncStatus = SyncStatus.IDLE
    last_sync_type: SyncType | None = None
    current_sync: SyncProgressResponse | None = None
    next_scheduled_sync: datetime | None = None

    # Quick stats from last sync
    total_value: Decimal | None = None
    total_unrealized_gain: Decimal | None = None
    holdings_count: int = 0


class SyncHistoryItem(BaseModel):
    """Single item in sync history."""

    sync_id: str
    sync_type: SyncType
    status: SyncStatus
    started_at: datetime
    completed_at: datetime | None = None
    duration_seconds: Decimal | None = None
    prices_synced: int = 0
    errors_count: int = 0


class SyncHistoryResponse(BaseModel):
    """Response for sync history."""

    portfolio_id: str
    history: list[SyncHistoryItem] = Field(default_factory=list)
    total_count: int = 0
