"""
The risk routes must address columns that exist.

Two endpoints were written against an imagined shape of `factor_exposures`:
they ordered by `FactorExposure.date` (the column is `as_of_date`) and read
`fe.factor_name` / `fe.exposure` from what is actually a wide table with one
column per factor beta. Both answered 500 with
"type object 'FactorExposure' has no attribute 'date'" - and the Risk page
displayed 0.00 rather than surfacing it, so nobody noticed.
"""

import ast
import inspect
from pathlib import Path

import pytest
from sqlalchemy import select

from vriddhi.data.models import FactorExposure

ROUTES = Path(__file__).resolve().parents[2] / "src" / "vriddhi" / "api" / "routes" / "risk.py"


def test_the_model_matches_the_table():
    """The wide shape these routes have to read."""
    columns = {c.name for c in FactorExposure.__table__.columns}

    assert "as_of_date" in columns
    assert "date" not in columns, "there is no bare `date` column to order by"
    # Long-format fields the routes used to assume.
    assert "factor_name" not in columns
    assert "exposure" not in columns
    # A representative sample of the per-factor beta columns.
    assert {"market_beta", "size_beta", "fii_ownership_beta", "promoter_beta"} <= columns


def test_ordering_by_as_of_date_compiles():
    statement = select(FactorExposure).order_by(FactorExposure.as_of_date.desc())

    assert "as_of_date" in str(statement.compile())


def test_risk_routes_never_touch_the_attributes_that_do_not_exist():
    """
    A textual guard, because these lines only raise when a portfolio actually
    has exposures on file - which no test fixture had, so the suite stayed
    green while both endpoints were broken in production.
    """
    source = ROUTES.read_text()
    tree = ast.parse(source)

    # Only the ORM alias. risk.py also defines a Pydantic FactorExposure whose
    # fields really are factor_name/beta, so matching on the loop variable
    # flags legitimate code - the table is what has to be addressed correctly.
    missing = {"date", "factor_name", "exposure"}
    offences = [
        f"line {node.lineno}: FactorExposureModel.{node.attr}"
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute)
        and node.attr in missing
        and getattr(node.value, "id", None) == "FactorExposureModel"
    ]

    assert not offences, "columns that do not exist on factor_exposures: " + ", ".join(offences)


@pytest.mark.parametrize("column", ["as_of_date", "market_beta"])
def test_the_model_attribute_is_usable(column):
    assert hasattr(FactorExposure, column)
    assert inspect.isdatadescriptor(getattr(FactorExposure, column))
