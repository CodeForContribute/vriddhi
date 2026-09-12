"""
Notifications routes.

Handles notification CRUD, marking as read, and filtering.
"""

from datetime import datetime
from enum import Enum
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from vriddhi.api.dependencies import get_db
from vriddhi.api.routes.auth import get_current_user
from vriddhi.data.models import Notification as NotificationModel
from vriddhi.data.models import NotificationCategory as NotificationCategoryEnum
from vriddhi.data.models import NotificationPreference as NotificationPreferenceModel
from vriddhi.services.notification_service import (
    NotificationCategory,
    NotificationChannel,
    NotificationStatus,
    get_notification_service,
)

logger = structlog.get_logger(__name__)
router = APIRouter()


# =============================================================================
# Enums and Models
# =============================================================================


class NotificationType(str, Enum):
    """Notification type categories (matches DB enum)."""

    PORTFOLIO_ALERTS = "portfolio_alerts"
    TAX_NOTIFICATIONS = "tax_notifications"
    MARKET_UPDATES = "market_updates"
    PRICE_ALERTS = "price_alerts"
    RISK_ALERTS = "risk_alerts"
    SECURITY = "security"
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
    read_at: datetime | None = None
    metadata: dict | None = None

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


class ChannelPreferences(BaseModel):
    """Preferences for a notification category."""

    email: bool = True
    sms: bool = False
    push: bool = True


class NotificationPreferencesRequest(BaseModel):
    """Request model for updating notification preferences."""

    email_enabled: bool | None = None
    sms_enabled: bool | None = None
    push_enabled: bool | None = None

    portfolio_alerts: ChannelPreferences | None = None
    tax_notifications: ChannelPreferences | None = None
    market_updates: ChannelPreferences | None = None
    price_alerts: ChannelPreferences | None = None
    risk_alerts: ChannelPreferences | None = None
    security: ChannelPreferences | None = None
    system: ChannelPreferences | None = None

    quiet_hours_enabled: bool | None = None
    quiet_hours_start: str | None = None
    quiet_hours_end: str | None = None
    timezone: str | None = None

    email_digest: bool | None = None
    digest_frequency: str | None = None


class NotificationPreferencesResponse(BaseModel):
    """Response model for notification preferences."""

    user_id: str
    email_enabled: bool
    sms_enabled: bool
    push_enabled: bool

    portfolio_alerts: dict
    tax_notifications: dict
    market_updates: dict
    price_alerts: dict
    risk_alerts: dict
    security: dict
    system: dict

    quiet_hours_enabled: bool
    quiet_hours_start: str
    quiet_hours_end: str
    timezone: str

    email_digest: bool
    digest_frequency: str


class TestNotificationRequest(BaseModel):
    """Request to send a test notification."""

    channel: str = Field(..., description="Channel: email, sms, or push")
    recipient: str | None = Field(None, description="Override recipient (email or phone)")


class NotificationHistoryResponse(BaseModel):
    """Response for notification history."""

    id: str
    channel: str
    category: str
    subject: str | None
    message: str
    status: str
    created_at: datetime
    sent_at: datetime | None
    error_message: str | None


class NotificationHealthResponse(BaseModel):
    """Response for notification service health."""

    email: bool
    sms: bool
    push: bool


# =============================================================================
# Helper functions for database operations
# =============================================================================


def _map_notification_type(api_type: NotificationType) -> NotificationCategoryEnum:
    """Map API notification type to DB enum."""
    return NotificationCategoryEnum(api_type.value)


# =============================================================================
# Routes
# =============================================================================


@router.get("/", response_model=NotificationListResponse)
async def list_notifications(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(10, ge=1, le=50, description="Items per page"),
    notification_type: NotificationType | None = Query(
        None, description="Filter by notification type"
    ),
    unread_only: bool = Query(False, description="Show only unread notifications"),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    List all notifications for the current user with pagination.

    Supports filtering by type and read status.
    """
    user_id = current_user["user_id"]
    user_uuid = UUID(user_id)

    # Build base query
    query = select(NotificationModel).where(NotificationModel.user_id == user_uuid)

    # Apply filters
    if notification_type:
        db_type = _map_notification_type(notification_type)
        query = query.where(NotificationModel.category == db_type)

    if unread_only:
        query = query.where(NotificationModel.is_read.is_(False))

    # Get total count
    count_query = select(func.count(NotificationModel.id)).where(
        NotificationModel.user_id == user_uuid
    )
    if notification_type:
        db_type = _map_notification_type(notification_type)
        count_query = count_query.where(NotificationModel.category == db_type)
    if unread_only:
        count_query = count_query.where(NotificationModel.is_read.is_(False))

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    # Get unread count (from all notifications, not filtered)
    unread_query = select(func.count(NotificationModel.id)).where(
        NotificationModel.user_id == user_uuid, NotificationModel.is_read.is_(False)
    )
    unread_result = await db.execute(unread_query)
    unread_count = unread_result.scalar() or 0

    # Apply sorting and pagination
    query = query.order_by(NotificationModel.created_at.desc())
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)

    result = await db.execute(query)
    notifications = result.scalars().all()

    total_pages = (total + page_size - 1) // page_size if total > 0 else 1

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
                id=str(n.id),
                type=NotificationType(n.category.value),
                priority=NotificationPriority(n.priority),
                title=n.title,
                message=n.message,
                read=n.is_read,
                created_at=n.created_at,
                read_at=n.read_at,
                metadata=n.metadata_json,
            )
            for n in notifications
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
    db: AsyncSession = Depends(get_db),
):
    """
    Get the count of unread notifications.

    Lightweight endpoint for badge updates.
    """
    user_id = current_user["user_id"]
    user_uuid = UUID(user_id)

    unread_query = select(func.count(NotificationModel.id)).where(
        NotificationModel.user_id == user_uuid, NotificationModel.is_read.is_(False)
    )
    result = await db.execute(unread_query)
    unread_count = result.scalar() or 0

    return {"unread_count": unread_count}


# =============================================================================
# Preferences Routes (MUST be before /{notification_id} to avoid route conflict)
# =============================================================================


CATEGORY_FIELDS = (
    "portfolio_alerts",
    "tax_notifications",
    "market_updates",
    "price_alerts",
    "risk_alerts",
    "security",
    "system",
)

DEFAULT_CHANNELS = {"email": True, "sms": False, "push": True, "in_app": True}


async def _get_or_create_preferences(db: AsyncSession, user_id: str) -> NotificationPreferenceModel:
    """
    The user's stored preferences, created with defaults on first read.

    These endpoints used to call an in-memory singleton, so every toggle
    returned 200 and was lost on restart while notification_preferences sat
    empty. The table has been there since migration 003.
    """
    user_uuid = UUID(user_id)
    prefs = (
        await db.execute(
            select(NotificationPreferenceModel).where(
                NotificationPreferenceModel.user_id == user_uuid
            )
        )
    ).scalar_one_or_none()

    if prefs is None:
        prefs = NotificationPreferenceModel(user_id=user_uuid, category_preferences={})
        db.add(prefs)
        await db.flush()

    return prefs


def _preferences_response(prefs: NotificationPreferenceModel) -> NotificationPreferencesResponse:
    categories = prefs.category_preferences or {}
    return NotificationPreferencesResponse(
        user_id=str(prefs.user_id),
        email_enabled=prefs.email_enabled,
        sms_enabled=prefs.sms_enabled,
        push_enabled=prefs.push_enabled,
        **{field: categories.get(field, dict(DEFAULT_CHANNELS)) for field in CATEGORY_FIELDS},
        quiet_hours_enabled=prefs.quiet_hours_enabled,
        quiet_hours_start=prefs.quiet_hours_start,
        quiet_hours_end=prefs.quiet_hours_end,
        timezone=prefs.timezone,
        email_digest=prefs.email_digest,
        digest_frequency=prefs.digest_frequency,
    )


@router.get("/preferences", response_model=NotificationPreferencesResponse)
async def get_notification_preferences(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get the current user's notification preferences."""
    prefs = await _get_or_create_preferences(db, current_user["user_id"])
    return _preferences_response(prefs)


@router.put("/preferences", response_model=NotificationPreferencesResponse)
async def update_notification_preferences(
    request: NotificationPreferencesRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Update the current user's notification preferences.

    Only provided fields will be updated.
    """
    user_id = current_user["user_id"]
    prefs = await _get_or_create_preferences(db, user_id)

    updates = {k: v for k, v in request.model_dump().items() if v is not None}

    categories = dict(prefs.category_preferences or {})
    for field in CATEGORY_FIELDS:
        if field in updates:
            categories[field] = updates.pop(field)
    prefs.category_preferences = categories

    for field, value in updates.items():
        if hasattr(prefs, field):
            setattr(prefs, field, value)

    await db.flush()

    logger.info(
        "notification_preferences_updated",
        user_id=user_id,
        updated_fields=sorted(request.model_dump(exclude_none=True)),
    )

    return _preferences_response(prefs)


@router.put("/{notification_id}/read", response_model=MarkReadResponse)
async def mark_notification_read(
    notification_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Mark a specific notification as read.
    """
    user_id = current_user["user_id"]
    user_uuid = UUID(user_id)

    try:
        notification_uuid = UUID(notification_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid notification ID format",
        )

    query = select(NotificationModel).where(
        NotificationModel.id == notification_uuid,
        NotificationModel.user_id == user_uuid,
    )
    result = await db.execute(query)
    notification = result.scalar_one_or_none()

    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )

    read_at = datetime.utcnow()
    notification.is_read = True
    notification.read_at = read_at
    await db.commit()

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
    db: AsyncSession = Depends(get_db),
):
    """
    Mark a specific notification as unread.
    """
    user_id = current_user["user_id"]
    user_uuid = UUID(user_id)

    try:
        notification_uuid = UUID(notification_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid notification ID format",
        )

    query = select(NotificationModel).where(
        NotificationModel.id == notification_uuid,
        NotificationModel.user_id == user_uuid,
    )
    result = await db.execute(query)
    notification = result.scalar_one_or_none()

    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )

    notification.is_read = False
    notification.read_at = None
    await db.commit()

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
    notification_type: NotificationType | None = Query(
        None, description="Only mark specific type as read"
    ),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Mark all notifications as read.

    Optionally filter by notification type.
    """
    user_id = current_user["user_id"]
    user_uuid = UUID(user_id)

    read_at = datetime.utcnow()

    # Build query for unread notifications
    query = select(NotificationModel).where(
        NotificationModel.user_id == user_uuid, NotificationModel.is_read.is_(False)
    )

    if notification_type:
        db_type = _map_notification_type(notification_type)
        query = query.where(NotificationModel.category == db_type)

    result = await db.execute(query)
    notifications = result.scalars().all()

    marked_count = len(notifications)
    for notification in notifications:
        notification.is_read = True
        notification.read_at = read_at

    await db.commit()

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
    db: AsyncSession = Depends(get_db),
):
    """
    Delete a specific notification.
    """
    user_id = current_user["user_id"]
    user_uuid = UUID(user_id)

    try:
        notification_uuid = UUID(notification_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid notification ID format",
        )

    query = select(NotificationModel).where(
        NotificationModel.id == notification_uuid,
        NotificationModel.user_id == user_uuid,
    )
    result = await db.execute(query)
    notification = result.scalar_one_or_none()

    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )

    await db.delete(notification)
    await db.commit()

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
async def list_notification_types(
    current_user: dict = Depends(get_current_user),
):
    """
    List all available notification types.

    Useful for building filter dropdowns.
    """
    return {
        "types": [
            {"value": t.value, "label": t.value.replace("_", " ").title()} for t in NotificationType
        ]
    }


@router.post("/test")
async def send_test_notification(
    request: TestNotificationRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Send a test notification to verify channel configuration.

    Useful for testing email, SMS, or push notification delivery.
    """
    user_id = current_user["user_id"]
    current_user.get("email", "user@example.com")
    service = get_notification_service()

    channel_map = {
        "email": NotificationChannel.EMAIL,
        "sms": NotificationChannel.SMS,
        "push": NotificationChannel.PUSH,
    }

    channel = channel_map.get(request.channel.lower())
    if not channel:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid channel: {request.channel}",
        )

    records = await service.send_notification(
        user_id=user_id,
        category=NotificationCategory.SYSTEM,
        template_name="system_test",
        context={
            "user_name": current_user.get("name", "User"),
            "message": "This is a test notification from Vriddhi.",
            "action_url": "https://app.vriddhi.app",
            "short_url": "t.co/test",
        },
        channels=[channel],
        recipient_email=request.recipient if channel == NotificationChannel.EMAIL else None,
        recipient_phone=request.recipient if channel == NotificationChannel.SMS else None,
        force=True,
    )

    if not records:
        return {
            "success": False,
            "message": f"No notification sent. Check your {request.channel} preferences.",
        }

    record = records[0]
    return {
        "success": record.status == NotificationStatus.SENT,
        "channel": request.channel,
        "status": record.status.value,
        "error": record.error_message,
    }


@router.get("/history", response_model=list[NotificationHistoryResponse])
async def get_notification_history(
    limit: int = Query(50, ge=1, le=200, description="Maximum notifications to return"),
    channel: str | None = Query(None, description="Filter by channel"),
    notification_status: str | None = Query(None, alias="status", description="Filter by status"),
    current_user: dict = Depends(get_current_user),
):
    """
    Get the history of sent notifications (Email/SMS/Push).

    Returns delivery status and any error messages.
    """
    user_id = current_user["user_id"]
    service = get_notification_service()

    # Parse channel filter
    channel_filter = None
    if channel:
        channel_map = {
            "email": NotificationChannel.EMAIL,
            "sms": NotificationChannel.SMS,
            "push": NotificationChannel.PUSH,
        }
        channel_filter = channel_map.get(channel.lower())

    # Parse status filter
    status_filter = None
    if notification_status:
        status_map = {
            "pending": NotificationStatus.PENDING,
            "sent": NotificationStatus.SENT,
            "delivered": NotificationStatus.DELIVERED,
            "failed": NotificationStatus.FAILED,
            "bounced": NotificationStatus.BOUNCED,
        }
        status_filter = status_map.get(notification_status.lower())

    records = service.get_notification_history(
        user_id=user_id,
        limit=limit,
        channel=channel_filter,
        status=status_filter,
    )

    return [
        NotificationHistoryResponse(
            id=r.id,
            channel=r.channel.value,
            category=r.category.value,
            subject=r.subject,
            message=r.message[:200] + "..." if len(r.message) > 200 else r.message,
            status=r.status.value,
            created_at=r.created_at,
            sent_at=r.sent_at,
            error_message=r.error_message,
        )
        for r in records
    ]


@router.get("/health", response_model=NotificationHealthResponse)
async def notification_service_health():
    """
    Check the health of notification delivery services.

    Returns status for email, SMS, and push providers.
    """
    service = get_notification_service()
    health = await service.check_health()

    return NotificationHealthResponse(
        email=health["email"],
        sms=health["sms"],
        push=health["push"],
    )


@router.get("/channels")
async def list_notification_channels(
    current_user: dict = Depends(get_current_user),
):
    """
    List all available notification channels.
    """
    return {
        "channels": [
            {
                "value": "email",
                "label": "Email",
                "description": "Receive notifications via email",
            },
            {
                "value": "sms",
                "label": "SMS",
                "description": "Receive notifications via text message",
            },
            {
                "value": "push",
                "label": "Push",
                "description": "Receive in-app push notifications",
            },
        ]
    }


@router.get("/categories")
async def list_notification_categories(
    current_user: dict = Depends(get_current_user),
):
    """
    List all notification categories with descriptions.
    """
    return {
        "categories": [
            {
                "value": "portfolio_alerts",
                "label": "Portfolio Alerts",
                "description": "Rebalancing recommendations, drift alerts, and allocation changes",
            },
            {
                "value": "tax_notifications",
                "label": "Tax Notifications",
                "description": "Tax loss harvesting opportunities and LTCG/STCG transitions",
            },
            {
                "value": "market_updates",
                "label": "Market Updates",
                "description": "Market regime changes, volatility alerts, and sector updates",
            },
            {
                "value": "price_alerts",
                "label": "Price Alerts",
                "description": "Price target notifications and 52-week high/low alerts",
            },
            {
                "value": "risk_alerts",
                "label": "Risk Alerts",
                "description": "Portfolio risk warnings, VaR breaches, and concentration alerts",
            },
            {
                "value": "security",
                "label": "Security",
                "description": "Login notifications, OTPs, and account security alerts",
            },
            {
                "value": "system",
                "label": "System",
                "description": "Sync status, maintenance notices, and system updates",
            },
        ]
    }


# Declared last on purpose: a path parameter matches any single segment, so
# with this above them GET /notifications/history, /health, /channels,
# /categories and /types/list were all swallowed by it and returned 422.
@router.get("/{notification_id}", response_model=NotificationResponse)
async def get_notification(
    notification_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get a specific notification by ID.
    """
    user_id = current_user["user_id"]
    user_uuid = UUID(user_id)

    try:
        notification_uuid = UUID(notification_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid notification ID format",
        )

    query = select(NotificationModel).where(
        NotificationModel.id == notification_uuid,
        NotificationModel.user_id == user_uuid,
    )
    result = await db.execute(query)
    notification = result.scalar_one_or_none()

    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )

    return NotificationResponse(
        id=str(notification.id),
        type=NotificationType(notification.category.value),
        priority=NotificationPriority(notification.priority),
        title=notification.title,
        message=notification.message,
        read=notification.is_read,
        created_at=notification.created_at,
        read_at=notification.read_at,
        metadata=notification.metadata_json,
    )
