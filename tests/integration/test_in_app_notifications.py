"""
In-app notifications: the durable feed behind the bell.

Before this, nothing in the codebase ever created a notification row, and the
literal notification routes were unreachable because a path-parameter route was
declared above them.
"""

import pytest
from sqlalchemy import select, text

from vriddhi.api.routes.notifications import router as notifications_router
from vriddhi.data.models import Notification, NotificationCategory
from vriddhi.services.in_app_notifications import (
    create_notification,
    notify_optimization_finished,
)


@pytest.mark.asyncio
async def test_create_notification_persists_a_row(test_db_session, test_user):
    await create_notification(
        test_db_session,
        user_id=test_user.id,
        title="Sync complete",
        message="Synced 7 holdings from Zerodha.",
        action_url="/portfolio",
    )
    await test_db_session.commit()

    stored = (await test_db_session.execute(select(Notification))).scalars().all()
    assert len(stored) == 1
    assert stored[0].title == "Sync complete"
    assert stored[0].is_read is False
    assert stored[0].action_url == "/portfolio"


@pytest.mark.asyncio
async def test_category_is_written_as_the_lowercase_database_label(test_db_session, test_user):
    """
    The enum column stores lowercase labels. Without values_callable SQLAlchemy
    sends the member NAME ("SYSTEM"), which Postgres rejects outright - the same
    bug that made "Add to Watchlist" fail.
    """
    await create_notification(
        test_db_session,
        user_id=test_user.id,
        title="Anything",
        message="Anything",
        category=NotificationCategory.SYSTEM,
    )
    await test_db_session.commit()

    raw = await test_db_session.execute(text("select category from notifications"))
    assert raw.scalar_one() == "system"


@pytest.mark.asyncio
async def test_optimization_notification_points_at_the_run(test_db_session, test_user):
    notification = await notify_optimization_finished(
        test_db_session,
        user_id=test_user.id,
        job_id="7f3a1b2c-0000-0000-0000-000000000000",
        portfolio_name="Long-term",
        succeeded=True,
    )
    await test_db_session.commit()

    assert notification.title == "Optimization complete"
    assert "Long-term" in notification.message
    assert notification.action_url.endswith("7f3a1b2c-0000-0000-0000-000000000000")
    assert notification.metadata_json["status"] == "completed"


@pytest.mark.asyncio
async def test_failed_optimization_explains_why(test_db_session, test_user):
    notification = await notify_optimization_finished(
        test_db_session,
        user_id=test_user.id,
        job_id="7f3a1b2c-0000-0000-0000-000000000000",
        portfolio_name="Long-term",
        succeeded=False,
        error="not enough price history",
    )
    await test_db_session.commit()

    assert notification.title == "Optimization failed"
    assert "not enough price history" in notification.message
    assert notification.priority == "high"


def test_notification_path_parameter_route_is_declared_last():
    """
    A path parameter matches any single segment, so /{notification_id} declared
    above /history, /health, /channels, /categories and /types/list swallowed
    all of them.
    """
    # Only GET matters here: the shadowing route is GET /{notification_id}, and
    # DELETE /{notification_id} shares the same path string.
    get_paths = [
        route.path
        for route in notifications_router.routes
        if "GET" in getattr(route, "methods", set())
    ]
    catch_all = "/{notification_id}"
    assert catch_all in get_paths

    shadowed = [path for path in get_paths[get_paths.index(catch_all) + 1 :] if "{" not in path]
    assert not shadowed, f"Unreachable, shadowed by {catch_all}: {shadowed}"
