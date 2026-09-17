"""
Optimization submission: the technique, one run at a time, and the payload.

These pin three faults found in the running app: the chosen method was dropped
before it reached the worker, nothing stopped two runs racing on one portfolio,
and constraints were sent under names the worker does not read.
"""

from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from vriddhi.api.dependencies import get_db
from vriddhi.api.main import app
from vriddhi.api.routes.auth import get_current_user, get_verified_current_user
from vriddhi.data.models import OptimizationRun

BODY = {
    "method": "min_variance",
    "risk_aversion": 3.0,
    "constraints": {"max_single_stock": 0.3, "max_sector": 0.6, "min_stocks": 2},
}


@pytest.fixture
def dispatched(monkeypatch):
    """Capture what would have been sent to Celery instead of dispatching it."""
    calls: list[dict] = []

    def fake_apply_async(*args, **kwargs):
        calls.append(kwargs)

        class Result:
            id = kwargs.get("task_id")

        return Result()

    monkeypatch.setattr(
        "vriddhi.api.routes.optimization.run_optimization.apply_async", fake_apply_async
    )
    return calls


@pytest.fixture
def client(test_db_session, test_user):
    async def _db():
        try:
            yield test_db_session
            await test_db_session.commit()
        except Exception:
            await test_db_session.rollback()
            raise

    user = {
        "user_id": str(test_user.id),
        "email": test_user.email,
        "name": test_user.full_name,
        "is_verified": True,
    }
    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_verified_current_user] = lambda: user

    transport = ASGITransport(app=app)
    yield AsyncClient(transport=transport, base_url="http://test")
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_requested_method_is_stored_and_dispatched(
    client, test_db_session, test_portfolio, dispatched
):
    async with client as http:
        response = await http.post(
            "/api/v1/optimize/", json={**BODY, "portfolio_id": str(test_portfolio.id)}
        )

    assert response.status_code == 202
    job_id = response.json()["job_id"]

    run = (
        await test_db_session.execute(
            select(OptimizationRun).where(OptimizationRun.id == UUID(job_id))
        )
    ).scalar_one()
    assert run.method == "min_variance", "the technique the user picked must be recorded"
    assert dispatched[0]["kwargs"]["method"] == "min_variance"
    # task_id must equal the job id, or cancelling revokes an id Celery never saw
    assert dispatched[0]["task_id"] == job_id


@pytest.mark.asyncio
async def test_constraints_are_translated_to_the_workers_names(client, test_portfolio, dispatched):
    """The worker reads max_weight/min_positions; the API's own names are ignored."""
    async with client as http:
        await http.post("/api/v1/optimize/", json={**BODY, "portfolio_id": str(test_portfolio.id)})

    sent = dispatched[0]["kwargs"]["constraints"]
    assert sent["max_weight"] == 0.3
    assert sent["min_positions"] == 2
    assert "max_single_stock" not in sent
    # Decimal survives model_dump() but neither JSONB nor Celery can encode it
    assert isinstance(sent["max_weight"], float)


@pytest.mark.asyncio
async def test_only_one_run_at_a_time_per_portfolio(client, test_portfolio, dispatched):
    async with client as http:
        first = await http.post(
            "/api/v1/optimize/", json={**BODY, "portfolio_id": str(test_portfolio.id)}
        )
        second = await http.post(
            "/api/v1/optimize/", json={**BODY, "portfolio_id": str(test_portfolio.id)}
        )

    assert first.status_code == 202
    assert second.status_code == 409

    detail = second.json()["detail"]
    assert detail["code"] == "optimization_already_running"
    # The UI needs the running job's id to show and offer to cancel it.
    assert detail["job_id"] == first.json()["job_id"]
    assert len(dispatched) == 1, "the rejected request must not queue a second job"


@pytest.mark.asyncio
async def test_a_finished_run_does_not_block_the_next_one(
    client, test_db_session, test_portfolio, dispatched
):
    async with client as http:
        first = await http.post(
            "/api/v1/optimize/", json={**BODY, "portfolio_id": str(test_portfolio.id)}
        )

        run = (
            await test_db_session.execute(
                select(OptimizationRun).where(OptimizationRun.id == UUID(first.json()["job_id"]))
            )
        ).scalar_one()
        run.status = "completed"
        await test_db_session.commit()

        second = await http.post(
            "/api/v1/optimize/", json={**BODY, "portfolio_id": str(test_portfolio.id)}
        )

    assert second.status_code == 202


@pytest.mark.asyncio
async def test_unknown_method_is_rejected(client, test_portfolio, dispatched):
    async with client as http:
        response = await http.post(
            "/api/v1/optimize/",
            json={"portfolio_id": str(test_portfolio.id), "method": "crystal_ball"},
        )

    assert response.status_code == 422
    assert not dispatched


@pytest.mark.asyncio
async def test_another_portfolio_can_run_at_the_same_time(
    client, test_db_session, test_user, test_portfolio, dispatched
):
    from vriddhi.data.models import Portfolio

    other = Portfolio(id=uuid4(), user_id=test_user.id, name="Second", is_active=True)
    test_db_session.add(other)
    await test_db_session.commit()

    async with client as http:
        first = await http.post(
            "/api/v1/optimize/", json={**BODY, "portfolio_id": str(test_portfolio.id)}
        )
        second = await http.post("/api/v1/optimize/", json={**BODY, "portfolio_id": str(other.id)})

    assert first.status_code == 202
    assert second.status_code == 202, "the limit is per portfolio, not per user"
