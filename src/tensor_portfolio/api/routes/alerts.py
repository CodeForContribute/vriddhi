"""
Alerts routes.

Handles system-wide alerts and notifications about market status,
maintenance windows, and important announcements.
"""

from datetime import datetime, date
from typing import Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tensor_portfolio.api.routes.auth import get_current_user
from tensor_portfolio.api.dependencies import get_db

logger = structlog.get_logger(__name__)
router = APIRouter()


# =============================================================================
# Response Models
# =============================================================================


class Alert(BaseModel):
    """System alert model."""

    id: str
    type: str  # market_status, maintenance, announcement, warning
    severity: str  # info, warning, critical
    title: str
    message: str
    is_active: bool
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    created_at: datetime


class AlertsResponse(BaseModel):
    """Response with list of alerts."""

    alerts: list[Alert]
    active_count: int


# =============================================================================
# Routes
# =============================================================================


def _get_market_status_alert() -> Optional[Alert]:
    """
    Generate market status alert based on current time.

    Indian market hours: 9:15 AM - 3:30 PM IST (Mon-Fri)
    """
    from datetime import timezone
    import pytz

    try:
        ist = pytz.timezone("Asia/Kolkata")
        now = datetime.now(ist)

        # Check if weekend
        if now.weekday() >= 5:  # Saturday = 5, Sunday = 6
            return Alert(
                id="market-closed-weekend",
                type="market_status",
                severity="info",
                title="Market Closed",
                message="Indian markets are closed for the weekend. Trading resumes Monday at 9:15 AM IST.",
                is_active=True,
                created_at=datetime.utcnow(),
            )

        market_open = now.replace(hour=9, minute=15, second=0, microsecond=0)
        market_close = now.replace(hour=15, minute=30, second=0, microsecond=0)
        pre_open = now.replace(hour=9, minute=0, second=0, microsecond=0)

        if now < pre_open:
            return Alert(
                id="market-pre-open",
                type="market_status",
                severity="info",
                title="Pre-Market",
                message=f"Markets open at 9:15 AM IST. Pre-open session starts at 9:00 AM.",
                is_active=True,
                created_at=datetime.utcnow(),
            )
        elif now >= market_close:
            return Alert(
                id="market-closed",
                type="market_status",
                severity="info",
                title="Market Closed",
                message="Indian markets are closed for the day. Trading resumes tomorrow at 9:15 AM IST.",
                is_active=True,
                created_at=datetime.utcnow(),
            )

        return None

    except Exception as e:
        logger.warning("failed_to_get_market_status", error=str(e))
        return None


@router.get("/", response_model=AlertsResponse)
async def list_alerts(
    include_inactive: bool = Query(False, description="Include inactive/expired alerts"),
    alert_type: Optional[str] = Query(None, description="Filter by alert type"),
    current_user: dict = Depends(get_current_user),
):
    """
    List all active system alerts.

    Returns market status, maintenance notices, and system announcements.
    """
    alerts = []

    # Add market status alert if applicable
    market_alert = _get_market_status_alert()
    if market_alert:
        alerts.append(market_alert)

    # In production, you would query alerts from database here:
    # db_alerts_result = await db.execute(
    #     select(AlertModel)
    #     .where(AlertModel.is_active == True)
    #     .order_by(AlertModel.severity.desc(), AlertModel.created_at.desc())
    # )
    # db_alerts = db_alerts_result.scalars().all()

    # Filter by type if specified
    if alert_type:
        alerts = [a for a in alerts if a.type == alert_type]

    # Filter inactive if not requested
    if not include_inactive:
        now = datetime.utcnow()
        alerts = [
            a for a in alerts
            if a.is_active and (a.ends_at is None or a.ends_at > now)
        ]

    active_count = len([a for a in alerts if a.is_active])

    logger.info(
        "listing_alerts",
        user_id=current_user.get("user_id"),
        alert_count=len(alerts),
        active_count=active_count,
    )

    return AlertsResponse(
        alerts=alerts,
        active_count=active_count,
    )


@router.get("/active-count")
async def get_active_alert_count(
    current_user: dict = Depends(get_current_user),
):
    """
    Get count of active alerts.

    Lightweight endpoint for badge/notification indicators.
    """
    alerts = []

    market_alert = _get_market_status_alert()
    if market_alert:
        alerts.append(market_alert)

    # In production, count from database
    # count_result = await db.execute(
    #     select(func.count(AlertModel.id))
    #     .where(AlertModel.is_active == True)
    # )
    # db_count = count_result.scalar() or 0

    return {"active_count": len(alerts)}


@router.get("/types")
async def list_alert_types(
    current_user: dict = Depends(get_current_user),
):
    """
    List all available alert types.
    """
    return {
        "types": [
            {"value": "market_status", "label": "Market Status", "description": "Market open/close notifications"},
            {"value": "maintenance", "label": "Maintenance", "description": "Scheduled maintenance windows"},
            {"value": "announcement", "label": "Announcement", "description": "Important system announcements"},
            {"value": "warning", "label": "Warning", "description": "System warnings and issues"},
        ]
    }
