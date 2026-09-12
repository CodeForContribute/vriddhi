"""
Guard: the ORM models must match the migrated database schema.

This exists because the two drifted apart silently and broke production paths
that no other test could see. The rest of the suite builds SQLite tables *from*
the models, so the models are true by construction there; only a real migrated
database can catch a model that invents or misses a column.

Symptoms this test would have caught:
  - optimization_runs had no `result`/`progress`/`error` columns, so every
    optimization submit failed with a 500 before reaching Celery.
  - TaxLot/Trade declared column names the database never had, so creating a
    tax lot raised TypeError and /tax/* returned 500.

Requires a migrated Postgres (`alembic upgrade head`); skips otherwise.
"""

import pytest
from sqlalchemy import create_engine, inspect

from vriddhi.config import settings
from vriddhi.data.models import Base


@pytest.fixture(scope="module")
def inspector():
    try:
        engine = create_engine(settings.database.url)
        insp = inspect(engine)
        has_alembic = insp.has_table("alembic_version")
    except Exception as exc:  # noqa: BLE001 - any connection failure means "no database"
        pytest.skip(f"no Postgres available for schema check: {exc}")

    if not has_alembic:
        pytest.skip("database is not migrated; run `alembic upgrade head` first")

    yield insp
    engine.dispose()


def test_every_model_table_exists(inspector):
    missing = [name for name in sorted(Base.metadata.tables) if not inspector.has_table(name)]
    assert not missing, (
        "Tables declared by the models but missing from the migrated database: "
        f"{missing}. Add a migration that creates them."
    )


def test_model_columns_match_migrated_columns(inspector):
    problems: list[str] = []

    for name, table in sorted(Base.metadata.tables.items()):
        if not inspector.has_table(name):
            continue  # reported by the test above

        db_columns = {col["name"] for col in inspector.get_columns(name)}
        model_columns = {col.name for col in table.columns}

        only_in_model = sorted(model_columns - db_columns)
        only_in_db = sorted(db_columns - model_columns)

        if only_in_model:
            problems.append(
                f"{name}: model declares {only_in_model} which the database does not have "
                "-> either add a migration or correct the model"
            )
        if only_in_db:
            problems.append(
                f"{name}: database has {only_in_db} which the model does not map "
                "-> the model is out of date; the migrated schema is the source of truth"
            )

    assert not problems, "Schema drift between models and migrations:\n  " + "\n  ".join(problems)
