"""
A sync that cannot save must not report success.

`_persist_price` built its INSERT with `id=uuid4()` and `updated_at=`, but
`prices` is keyed on (security_id, date) and has neither column, so every
insert raised "Unconsumed column names: id". The exception was swallowed into
a logger.warning, and `_sync_prices` had already appended status="success"
before even attempting the write - so the endpoint returned
`status: completed, prices_synced: 2` having written nothing at all.
"""

import inspect
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest

from vriddhi.data.models import Price
from vriddhi.services.sync_service import SyncService


class FakeResult:
    def __init__(self, value):
        self._value = value

    def scalar_one_or_none(self):
        return self._value


class RecordingSession:
    """Captures the statement instead of running it."""

    def __init__(self, security=None, fail: bool = False):
        if security is False:
            security = None
        elif security is None:
            security = SimpleNamespace(id=uuid4())
        self.security = security
        self.fail = fail
        self.statements = []
        self.flushed = False

    async def execute(self, statement):
        text = str(statement)
        if text.lstrip().upper().startswith("SELECT"):
            return FakeResult(self.security)
        if self.fail:
            raise RuntimeError("Unconsumed column names: id")
        self.statements.append(statement)
        return FakeResult(None)

    async def flush(self):
        self.flushed = True


@pytest.fixture
def service():
    return SyncService.__new__(SyncService)


async def persist(service, session, fail=False):
    service.db = session
    return await service._persist_price("RELIANCE", Decimal("1257.50"), date(2026, 9, 12))


@pytest.mark.asyncio
async def test_the_insert_matches_the_prices_table(service):
    """
    The row is keyed on (security_id, date). Sending a surrogate id or an
    updated_at is what made every write fail.
    """
    session = RecordingSession()

    assert await persist(service, session) is True

    compiled = session.statements[0].compile()
    columns = {c.name for c in compiled.statement.table.columns}
    # _values is keyed by Column objects; compare names or the
    # membership assertions below are vacuously true.
    sent = {c.name for c in (compiled.statement._values or {})}

    assert "id" not in sent, "prices has no id column"
    assert "updated_at" not in sent, "prices has no updated_at column"
    assert sent <= columns, f"columns not on the table: {sent - columns}"


@pytest.mark.asyncio
async def test_adj_close_is_filled(service):
    """adj_close is NOT NULL; omitting it trades one failure for another."""
    session = RecordingSession()

    await persist(service, session)

    sent = {c.name for c in session.statements[0].compile().statement._values}
    assert "adj_close" in sent
    assert {c.name for c in Price.__table__.columns if not c.nullable} <= (
        set(sent) | {c.name for c in Price.__table__.columns if c.default or c.server_default}
    ), "every NOT NULL column must be given a value or have a default"


@pytest.mark.asyncio
async def test_a_failed_write_returns_false(service):
    session = RecordingSession(fail=True)

    assert await persist(service, session) is False


@pytest.mark.asyncio
async def test_an_unknown_symbol_returns_false(service):
    session = RecordingSession(security=False)

    assert await persist(service, session) is False


def test_the_result_is_recorded_after_the_write_not_before():
    """
    Ordering is the whole bug: the success result used to be appended first,
    so the write's outcome could not affect what the user was told.
    """
    source = inspect.getsource(SyncService._sync_prices)

    persist_at = source.index("_persist_price")
    append_at = source.index("results.append")
    assert persist_at < append_at, "the write must be attempted before the result is recorded"
    assert 'status="success" if persisted else "failed"' in source
