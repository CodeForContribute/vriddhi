"""
Notification preferences have to survive a restart.

Both endpoints called an in-memory singleton and returned 200, so every
toggle in Settings looked saved and was gone the moment the worker recycled.
The notification_preferences table has existed since migration 003 and held
zero rows; there was no ORM model for it at all.
"""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from vriddhi.api.dependencies import get_db
from vriddhi.api.main import app
from vriddhi.api.routes.auth import get_current_user
from vriddhi.data.models import NotificationPreference


@pytest.fixture
def client(test_db_session, test_user):
    async def _db():
        try:
            yield test_db_session
            await test_db_session.commit()
        except Exception:
            await test_db_session.rollback()
            raise

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = lambda: {
        "user_id": str(test_user.id),
        "email": test_user.email,
        "name": test_user.full_name,
        "is_verified": True,
    }
    transport = ASGITransport(app=app)
    yield AsyncClient(transport=transport, base_url="http://test")
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_a_toggle_reaches_the_database(client, test_db_session, test_user):
    async with client as http:
        response = await http.put(
            "/api/v1/notifications/preferences", json={"sms_enabled": True}
        )

    assert response.status_code == 200
    assert response.json()["sms_enabled"] is True

    stored = (
        await test_db_session.execute(
            select(NotificationPreference).where(NotificationPreference.user_id == test_user.id)
        )
    ).scalar_one()
    assert stored.sms_enabled is True, "the row is what survives a restart"


@pytest.mark.asyncio
async def test_preferences_read_back_after_being_set(client):
    async with client as http:
        await http.put(
            "/api/v1/notifications/preferences",
            json={"email_enabled": False, "digest_frequency": "weekly"},
        )
        response = await http.get("/api/v1/notifications/preferences")

    data = response.json()
    assert data["email_enabled"] is False
    assert data["digest_frequency"] == "weekly"


@pytest.mark.asyncio
async def test_per_category_channels_are_stored(client, test_db_session, test_user):
    async with client as http:
        response = await http.put(
            "/api/v1/notifications/preferences",
            json={"price_alerts": {"email": False, "sms": True, "push": False}},
        )

    assert response.json()["price_alerts"]["sms"] is True

    stored = (
        await test_db_session.execute(
            select(NotificationPreference).where(NotificationPreference.user_id == test_user.id)
        )
    ).scalar_one()
    assert stored.category_preferences["price_alerts"]["sms"] is True


@pytest.mark.asyncio
async def test_a_first_read_creates_defaults_rather_than_404ing(
    client, test_db_session, test_user
):
    async with client as http:
        response = await http.get("/api/v1/notifications/preferences")

    assert response.status_code == 200
    data = response.json()
    assert data["email_enabled"] is True
    assert data["timezone"] == "Asia/Kolkata", "defaults are set for the Indian market"

    rows = (
        (
            await test_db_session.execute(
                select(NotificationPreference).where(
                    NotificationPreference.user_id == test_user.id
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(rows) == 1


@pytest.mark.asyncio
async def test_updating_one_field_leaves_the_others_alone(client):
    async with client as http:
        await http.put("/api/v1/notifications/preferences", json={"sms_enabled": True})
        await http.put("/api/v1/notifications/preferences", json={"email_digest": True})
        response = await http.get("/api/v1/notifications/preferences")

    data = response.json()
    assert data["sms_enabled"] is True, "the second update must not reset the first"
    assert data["email_digest"] is True
