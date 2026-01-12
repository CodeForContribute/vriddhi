"""
Notifications routes.

Handles notification CRUD, marking as read, and filtering.
"""

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from tensor_portfolio.api.routes.auth import get_current_user

logger = structlog.get_logger(__name__)
router = APIRouter()


# =============================================================================
# Enums and Models
# =============================================================================


class NotificationType(str, Enum):
    """Notification type categories."""

    PORTFOLIO_REBALANCE = "portfolio_rebalance"
    TAX_LOSS_HARVESTING = "tax_loss_harvesting"
    MARKET_REGIME = "market_regime"
    PRICE_ALERT = "price_alert"
    RISK_ALERT = "risk_alert"
    SYSTEM = "system"


class NotificationPriority(str, Enum):
    """Notification priority levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class NotificationResponse(BaseModel):
    """Notification response model."""

    id: str
    type: NotificationType
    priority: NotificationPriority
    title: str
    message: str
    read: bool
    created_at: datetime
    read_at: Optional[datetime] = None
    metadata: Optional[dict] = None

    class Config:
        from_attributes = True


class NotificationListResponse(BaseModel):
    """Paginated notification list response."""

    notifications: list[NotificationResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
    unread_count: int


class MarkReadResponse(BaseModel):
    """Response for marking notification as read."""

    id: str
    read: bool
    read_at: datetime


class MarkAllReadResponse(BaseModel):
    """Response for marking all notifications as read."""

    marked_count: int
    read_at: datetime


class DeleteNotificationResponse(BaseModel):
    """Response for deleting a notification."""

    id: str
    deleted: bool


# =============================================================================
# In-memory storage (would be database in production)
# =============================================================================

# Store notifications per user
_user_notifications: dict[str, list[dict]] = {}


def _get_mock_notifications(user_id: str) -> list[dict]:
    """Get or create mock notifications for a user."""
    if user_id not in _user_notifications:
        _user_notifications[user_id] = [
            {
                "id": str(uuid4()),
                "type": NotificationType.PORTFOLIO_REBALANCE,
                "priority": NotificationPriority.HIGH,
                "title": "Portfolio Rebalance Recommended",
                "message": "Your portfolio has drifted 5% from target allocation. Consider rebalancing to maintain your risk profile.",
                "read": False,
                "created_at": datetime(2026, 1, 12, 10, 30, 0),
                "read_at": None,
                "metadata": {"drift_percent": 5.2, "affected_assets": ["RELIANCE", "TCS", "HDFCBANK"]},
            },
            {
                "id": str(uuid4()),
                "type": NotificationType.TAX_LOSS_HARVESTING,
                "priority": NotificationPriority.MEDIUM,
                "title": "Tax Loss Harvesting Opportunity",
                "message": "Potential tax savings of Rs 15,000 identified. INFY and WIPRO show unrealized losses that can offset gains.",
                "read": False,
                "created_at": datetime(2026, 1, 12, 7, 15, 0),
                "read_at": None,
                "metadata": {"potential_savings": 15000, "symbols": ["INFY", "WIPRO"]},
            },
            {
                "id": str(uuid4()),
                "type": NotificationType.MARKET_REGIME,
                "priority": NotificationPriority.MEDIUM,
                "title": "Market Regime Change Detected",
                "message": "Detected shift to Bull-HighVol regime. Consider adjusting portfolio exposure.",
                "read": True,
                "created_at": datetime(2026, 1, 11, 14, 0, 0),
                "read_at": datetime(2026, 1, 11, 16, 30, 0),
                "metadata": {"from_regime": "Bull-LowVol", "to_regime": "Bull-HighVol", "confidence": 0.85},
            },
            {
                "id": str(uuid4()),
                "type": NotificationType.PRICE_ALERT,
                "priority": NotificationPriority.LOW,
                "title": "Price Target Reached: RELIANCE",
                "message": "RELIANCE has reached your price target of Rs 2,850. Current price: Rs 2,875.",
                "read": True,
                "created_at": datetime(2026, 1, 10, 9, 45, 0),
                "read_at": datetime(2026, 1, 10, 11, 0, 0),
                "metadata": {"symbol": "RELIANCE", "target_price": 2850, "current_price": 2875},
            },
            {
                "id": str(uuid4()),
                "type": NotificationType.RISK_ALERT,
                "priority": NotificationPriority.HIGH,
                "title": "Portfolio Risk Elevated",
                "message": "Your portfolio VaR has increased by 15% due to increased market volatility. Consider hedging strategies.",
                "read": False,
                "created_at": datetime(2026, 1, 9, 16, 20, 0),
                "read_at": None,
                "metadata": {"var_increase": 15, "current_var": 125000},
            },
            {
                "id": str(uuid4()),
                "type": NotificationType.TAX_LOSS_HARVESTING,
                "priority": NotificationPriority.MEDIUM,
                "title": "STCG to LTCG Transition",
                "message": "TCS holding will become LTCG eligible in 5 days. Consider holding for tax benefits.",
                "read": False,
                "created_at": datetime(2026, 1, 8, 8, 0, 0),
                "read_at": None,
                "metadata": {"symbol": "TCS", "days_remaining": 5, "potential_tax_savings": 8500},
            },
            {
                "id": str(uuid4()),
                "type": NotificationType.SYSTEM,
                "priority": NotificationPriority.LOW,
                "title": "Sync Completed Successfully",
                "message": "Portfolio sync completed. 5 holdings updated with latest prices.",
                "read": True,
                "created_at": datetime(2026, 1, 7, 18, 30, 0),
                "read_at": datetime(2026, 1, 7, 19, 0, 0),
                "metadata": {"holdings_updated": 5, "sync_duration_ms": 1250},
            },
            {
                "id": str(uuid4()),
                "type": NotificationType.PORTFOLIO_REBALANCE,
                "priority": NotificationPriority.MEDIUM,
                "title": "Sector Concentration Alert",
                "message": "Banking sector now represents 35% of your portfolio, exceeding your 30% limit.",
                "read": True,
                "created_at": datetime(2026, 1, 6, 11, 15, 0),
                "read_at": datetime(2026, 1, 6, 14, 0, 0),
                "metadata": {"sector": "Banking", "current_weight": 35, "limit": 30},
            },
            {
                "id": str(uuid4()),
                "type": NotificationType.PRICE_ALERT,
                "priority": NotificationPriority.LOW,
                "title": "52-Week High: HDFCBANK",
                "message": "HDFCBANK has reached a new 52-week high of Rs 1,720.",
                "read": True,
                "created_at": datetime(2026, 1, 5, 15, 45, 0),
                "read_at": datetime(2026, 1, 5, 16, 0, 0),
                "metadata": {"symbol": "HDFCBANK", "high_price": 1720, "previous_high": 1685},
            },
            {
                "id": str(uuid4()),
                "type": NotificationType.MARKET_REGIME,
                "priority": NotificationPriority.MEDIUM,
                "title": "Volatility Index Spike",
                "message": "India VIX has spiked 20% today. Consider reviewing your risk exposure.",
                "read": True,
                "created_at": datetime(2026, 1, 4, 10, 30, 0),
                "read_at": datetime(2026, 1, 4, 12, 0, 0),
                "metadata": {"vix_change": 20, "current_vix": 18.5},
            },
        ]
    return _user_notifications[user_id]


# =============================================================================
# Routes
# =============================================================================


@router.get("/", response_model=NotificationListResponse)
async def list_notifications(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(10, ge=1, le=50, description="Items per page"),
    notification_type: Optional[NotificationType] = Query(None, description="Filter by notification type"),
    unread_only: bool = Query(False, description="Show only unread notifications"),
    current_user: dict = Depends(get_current_user),
):
    """
    List all notifications for the current user with pagination.

    Supports filtering by type and read status.
    """
    user_id = current_user["user_id"]
    notifications = _get_mock_notifications(user_id)

    # Apply filters
    filtered = notifications.copy()

    if notification_type:
        filtered = [n for n in filtered if n["type"] == notification_type]

    if unread_only:
        filtered = [n for n in filtered if not n["read"]]

    # Sort by created_at descending (newest first)
    filtered.sort(key=lambda x: x["created_at"], reverse=True)

    # Calculate pagination
    total = len(filtered)
    total_pages = (total + page_size - 1) // page_size
    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size

    paginated = filtered[start_idx:end_idx]

    # Calculate unread count (from all notifications, not filtered)
    unread_count = sum(1 for n in notifications if not n["read"])

    logger.info(
        "listing_notifications",
        user_id=user_id,
        total=total,
        page=page,
        unread_count=unread_count,
    )

    return NotificationListResponse(
        notifications=[
            NotificationResponse(
                id=n["id"],
                type=n["type"],
                priority=n["priority"],
                title=n["title"],
                message=n["message"],
                read=n["read"],
                created_at=n["created_at"],
                read_at=n["read_at"],
                metadata=n.get("metadata"),
            )
            for n in paginated
        ],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        unread_count=unread_count,
    )


@router.get("/unread-count")
async def get_unread_count(
    current_user: dict = Depends(get_current_user),
):
    """
    Get the count of unread notifications.

    Lightweight endpoint for badge updates.
    """
    user_id = current_user["user_id"]
    notifications = _get_mock_notifications(user_id)
    unread_count = sum(1 for n in notifications if not n["read"])

    return {"unread_count": unread_count}


@router.get("/{notification_id}", response_model=NotificationResponse)
async def get_notification(
    notification_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Get a specific notification by ID.
    """
    user_id = current_user["user_id"]
    notifications = _get_mock_notifications(user_id)

    notification = next((n for n in notifications if n["id"] == notification_id), None)

    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )

    return NotificationResponse(
        id=notification["id"],
        type=notification["type"],
        priority=notification["priority"],
        title=notification["title"],
        message=notification["message"],
        read=notification["read"],
        created_at=notification["created_at"],
        read_at=notification["read_at"],
        metadata=notification.get("metadata"),
    )


@router.put("/{notification_id}/read", response_model=MarkReadResponse)
async def mark_notification_read(
    notification_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Mark a specific notification as read.
    """
    user_id = current_user["user_id"]
    notifications = _get_mock_notifications(user_id)

    notification = next((n for n in notifications if n["id"] == notification_id), None)

    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )

    read_at = datetime.utcnow()
    notification["read"] = True
    notification["read_at"] = read_at

    logger.info(
        "notification_marked_read",
        user_id=user_id,
        notification_id=notification_id,
    )

    return MarkReadResponse(
        id=notification_id,
        read=True,
        read_at=read_at,
    )


@router.put("/{notification_id}/unread", response_model=MarkReadResponse)
async def mark_notification_unread(
    notification_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Mark a specific notification as unread.
    """
    user_id = current_user["user_id"]
    notifications = _get_mock_notifications(user_id)

    notification = next((n for n in notifications if n["id"] == notification_id), None)

    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )

    notification["read"] = False
    notification["read_at"] = None

    logger.info(
        "notification_marked_unread",
        user_id=user_id,
        notification_id=notification_id,
    )

    return MarkReadResponse(
        id=notification_id,
        read=False,
        read_at=datetime.utcnow(),  # Return current time for consistency
    )


@router.put("/read-all", response_model=MarkAllReadResponse)
async def mark_all_notifications_read(
    notification_type: Optional[NotificationType] = Query(None, description="Only mark specific type as read"),
    current_user: dict = Depends(get_current_user),
):
    """
    Mark all notifications as read.

    Optionally filter by notification type.
    """
    user_id = current_user["user_id"]
    notifications = _get_mock_notifications(user_id)

    read_at = datetime.utcnow()
    marked_count = 0

    for notification in notifications:
        if notification["read"]:
            continue

        if notification_type and notification["type"] != notification_type:
            continue

        notification["read"] = True
        notification["read_at"] = read_at
        marked_count += 1

    logger.info(
        "all_notifications_marked_read",
        user_id=user_id,
        marked_count=marked_count,
        notification_type=notification_type,
    )

    return MarkAllReadResponse(
        marked_count=marked_count,
        read_at=read_at,
    )


@router.delete("/{notification_id}", response_model=DeleteNotificationResponse)
async def delete_notification(
    notification_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Delete a specific notification.
    """
    user_id = current_user["user_id"]
    notifications = _get_mock_notifications(user_id)

    notification_idx = next(
        (i for i, n in enumerate(notifications) if n["id"] == notification_id),
        None,
    )

    if notification_idx is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )

    notifications.pop(notification_idx)

    logger.info(
        "notification_deleted",
        user_id=user_id,
        notification_id=notification_id,
    )

    return DeleteNotificationResponse(
        id=notification_id,
        deleted=True,
    )


@router.get("/types/list")
async def list_notification_types():
    """
    List all available notification types.

    Useful for building filter dropdowns.
    """
    return {
        "types": [
            {"value": t.value, "label": t.value.replace("_", " ").title()}
            for t in NotificationType
        ]
    }
