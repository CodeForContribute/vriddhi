"""
In-app notifications: the durable feed behind the bell.

Deliberately separate from notification_service.py, which only delivers email,
SMS and push and keeps its history in memory. Nothing in the codebase wrote a
notification row before this module existed, which is why the bell was always
empty: rows written here survive restarts and are what /notifications reads.
"""

from typing import Any
from uuid import UUID, uuid4

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from vriddhi.data.models import Notification, NotificationCategory

logger = structlog.get_logger(__name__)


async def create_notification(
    db: AsyncSession,
    *,
    user_id: UUID,
    title: str,
    message: str,
    category: NotificationCategory = NotificationCategory.SYSTEM,
    priority: str = "medium",
    action_url: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> Notification:
    """
    Write one in-app notification. The caller owns the transaction.

    Args:
        user_id: recipient
        title: short headline, shown in the bell
        message: one or two sentences explaining what happened
        category: maps to the user's notification preferences
        action_url: where clicking the notification should take the user
        metadata: structured extras (ids, figures) for the UI to use
    """
    notification = Notification(
        id=uuid4(),
        user_id=user_id,
        category=category,
        priority=priority,
        title=title,
        message=message,
        action_url=action_url,
        metadata_json=metadata,
    )
    db.add(notification)
    await db.flush()

    logger.info(
        "notification_created",
        user_id=str(user_id),
        category=category.value,
        title=title,
    )
    return notification


async def notify_optimization_finished(
    db: AsyncSession,
    *,
    user_id: UUID,
    job_id: UUID | str,
    portfolio_name: str,
    succeeded: bool,
    error: str | None = None,
) -> Notification:
    """
    Tell a user their optimization run has finished.

    An optimization can take minutes, so the user will usually have navigated
    away. This row is what tells them the result is ready when they come back.
    """
    if succeeded:
        title = "Optimization complete"
        message = f"Your optimization for {portfolio_name} is ready to view."
    else:
        title = "Optimization failed"
        message = (
            f"The optimization for {portfolio_name} could not be completed"
            f"{f': {error}' if error else '.'}"
        )

    return await create_notification(
        db,
        user_id=user_id,
        title=title,
        message=message,
        category=NotificationCategory.PORTFOLIO_ALERTS,
        priority="high" if not succeeded else "medium",
        action_url=f"/optimize?job={job_id}",
        metadata={"job_id": str(job_id), "status": "completed" if succeeded else "failed"},
    )
