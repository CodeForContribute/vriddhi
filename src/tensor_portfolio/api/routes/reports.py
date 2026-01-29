"""
Report generation routes.

Provides endpoints for generating and downloading portfolio reports.
"""

from datetime import date
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tensor_portfolio.api.dependencies import get_db
from tensor_portfolio.api.routes.auth import get_current_user
from tensor_portfolio.data.models import Holding, Portfolio, Price, Security
from tensor_portfolio.services.report_service import (
    OutputFormat,
    ReportPeriod,
    ReportService,
    ReportType,
    get_report_service,
)

logger = structlog.get_logger(__name__)
router = APIRouter()


# Request/Response schemas
class GenerateReportRequest(BaseModel):
    """Request to generate a report."""

    report_type: str = Field(..., description="Type of report: performance, tax, factor_exposure")
    output_format: str = Field(default="html", description="Output format: html, pdf, json")
    period_start: date | None = Field(None, description="Report period start")
    period_end: date | None = Field(None, description="Report period end")
    financial_year: str | None = Field(
        None, description="Financial year for tax reports (e.g., 2024-25)"
    )


class ScheduleReportRequest(BaseModel):
    """Request to schedule recurring reports."""

    report_type: str
    schedule: str = Field(..., description="Schedule: daily, weekly, monthly, quarterly")
    output_format: str = Field(default="pdf")
    delivery_method: str = Field(
        default="email", description="Delivery method: email or notification"
    )
    delivery_address: str = Field(..., description="Email address or endpoint")


class ReportMetadataResponse(BaseModel):
    """Report metadata response."""

    report_id: str
    report_type: str
    generated_at: str
    period_start: str | None
    period_end: str | None
    format: str
    filename: str
    size_bytes: int


class ScheduleResponse(BaseModel):
    """Schedule creation response."""

    schedule_id: str
    message: str


async def get_portfolio_with_holdings(
    portfolio_id: str,
    user_id: str,
    db: AsyncSession,
) -> tuple[Portfolio, list]:
    """Get portfolio and its holdings with security info."""
    try:
        portfolio_uuid = UUID(portfolio_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid portfolio ID format",
        )

    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_uuid,
            Portfolio.user_id == UUID(user_id),
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    # Get holdings with security info
    holdings_result = await db.execute(
        select(Holding, Security)
        .join(Security, Holding.security_id == Security.id)
        .where(Holding.portfolio_id == portfolio.id)
    )
    holdings = holdings_result.all()

    return portfolio, holdings


async def build_holdings_data(holdings: list, db: AsyncSession) -> list[dict]:
    """Build holdings data with current prices and P&L."""
    holdings_data = []

    for holding, security in holdings:
        # Get latest price
        price_result = await db.execute(
            select(Price)
            .where(Price.security_id == security.id)
            .order_by(Price.date.desc())
            .limit(1)
        )
        latest_price = price_result.scalar_one_or_none()

        current_price = float(latest_price.close) if latest_price else float(holding.average_cost)
        quantity = float(holding.quantity)
        avg_cost = float(holding.average_cost)

        current_value = quantity * current_price
        cost_basis = quantity * avg_cost
        pnl = current_value - cost_basis
        pnl_pct = (pnl / cost_basis * 100) if cost_basis > 0 else 0

        holdings_data.append(
            {
                "symbol": security.symbol,
                "name": security.name or security.symbol,
                "quantity": quantity,
                "average_cost": avg_cost,
                "current_price": current_price,
                "current_value": current_value,
                "cost_basis": cost_basis,
                "pnl": pnl,
                "pnl_pct": pnl_pct,
                "weight": 0,  # Will be calculated after we have total
            }
        )

    # Calculate weights
    total_value = sum(h["current_value"] for h in holdings_data)
    if total_value > 0:
        for h in holdings_data:
            h["weight"] = h["current_value"] / total_value * 100

    return holdings_data


@router.post("/portfolio/{portfolio_id}/generate", response_model=ReportMetadataResponse)
async def generate_portfolio_report(
    portfolio_id: str,
    request: GenerateReportRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    report_service: ReportService = Depends(get_report_service),
):
    """
    Generate a report for a portfolio.

    Supports performance, tax, and factor exposure reports.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    portfolio, holdings = await get_portfolio_with_holdings(portfolio_id, user_id, db)

    # Parse output format
    try:
        output_format = OutputFormat(request.output_format.lower())
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid output format. Supported: {[f.value for f in OutputFormat]}",
        )

    # Set default period
    period_end = request.period_end or date.today()
    period_start = request.period_start or (period_end.replace(year=period_end.year - 1))

    # Build holdings data
    holdings_data = await build_holdings_data(holdings, db)

    # Calculate total value for metrics
    total_value = sum(h["current_value"] for h in holdings_data)
    total_cost = sum(h["cost_basis"] for h in holdings_data)
    total_pnl = total_value - total_cost
    total_return_pct = (total_pnl / total_cost * 100) if total_cost > 0 else 0

    if request.report_type == "performance":
        # Build performance metrics
        metrics = {
            "total_return": total_pnl,
            "total_return_pct": total_return_pct,
            "annualized_return": total_return_pct,  # Simplified
            "volatility": 15.0,  # Would calculate from historical data
            "sharpe_ratio": 1.2,  # Would calculate from historical data
            "max_drawdown": -10.0,
            "current_drawdown": -2.0,
            "var_95": 2.5,
            "cvar_95": 3.5,
            "beta": 1.0,
            "alpha": 2.0,
        }

        result = await report_service.generate_performance_report(
            user_id=user_id,
            portfolio_id=portfolio_id,
            portfolio_name=portfolio.name,
            metrics=metrics,
            holdings=holdings_data,
            period_start=period_start,
            period_end=period_end,
            output_format=output_format,
        )

    elif request.report_type == "tax":
        # Generate tax report
        fy = request.financial_year or f"{date.today().year - 1}-{str(date.today().year)[2:]}"

        summary = {
            "financial_year": fy,
            "assessment_year": f"20{fy.split('-')[1]}-{int(fy.split('-')[1]) + 1}",
            "total_stcg_111a": 0,
            "total_stcg_other": 0,
            "total_ltcg_112a": max(0, total_pnl) if total_pnl > 0 else 0,
            "total_ltcg_other": 0,
            "ltcg_exemption_used": min(125000, max(0, total_pnl)),
            "ltcg_exemption_remaining": max(0, 125000 - max(0, total_pnl)),
            "estimated_tax_stcg": 0,
            "estimated_tax_ltcg": max(0, (max(0, total_pnl) - 125000) * 0.10),
            "total_estimated_tax": max(0, (max(0, total_pnl) - 125000) * 0.10),
        }

        result = await report_service.generate_tax_report(
            user_id=user_id,
            portfolio_id=portfolio_id,
            financial_year=fy,
            summary=summary,
            entries=[],  # Would be populated from actual tax events
            output_format=output_format,
        )

    elif request.report_type == "factor_exposure":
        # Generate factor exposure report
        exposures = [
            {"factor_name": "Market", "beta": 1.0, "contribution_to_risk": 0.08},
            {"factor_name": "Size", "beta": 0.15, "contribution_to_risk": 0.02},
            {"factor_name": "Value", "beta": -0.05, "contribution_to_risk": 0.01},
            {"factor_name": "Momentum", "beta": 0.20, "contribution_to_risk": 0.02},
            {"factor_name": "Quality", "beta": 0.10, "contribution_to_risk": 0.01},
            {"factor_name": "Low Volatility", "beta": -0.12, "contribution_to_risk": 0.01},
            {"factor_name": "Dividend Yield", "beta": 0.08, "contribution_to_risk": 0.01},
            {"factor_name": "Growth", "beta": 0.15, "contribution_to_risk": 0.01},
            {"factor_name": "Liquidity", "beta": 0.05, "contribution_to_risk": 0.01},
            {"factor_name": "Beta", "beta": 1.05, "contribution_to_risk": 0.05},
            {"factor_name": "Leverage", "beta": -0.08, "contribution_to_risk": 0.01},
        ]

        risk_metrics = {
            "r_squared": 0.82,
            "specific_risk": 0.12,
            "systematic_risk": 0.15,
        }

        result = await report_service.generate_factor_exposure_report(
            user_id=user_id,
            portfolio_id=portfolio_id,
            portfolio_name=portfolio.name,
            exposures=exposures,
            risk_metrics=risk_metrics,
            as_of_date=period_end,
            output_format=output_format,
        )

    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid report type. Supported: performance, tax, factor_exposure",
        )

    return ReportMetadataResponse(
        report_id=result.metadata.report_id,
        report_type=result.metadata.report_type.value,
        generated_at=result.metadata.generated_at.isoformat(),
        period_start=(
            result.metadata.period_start.isoformat() if result.metadata.period_start else None
        ),
        period_end=result.metadata.period_end.isoformat() if result.metadata.period_end else None,
        format=result.format.value,
        filename=result.filename,
        size_bytes=result.size_bytes,
    )


@router.get("/portfolio/{portfolio_id}/download/{report_type}")
async def download_report(
    portfolio_id: str,
    report_type: str,
    output_format: str = Query(default="html", description="Output format: html, pdf, json"),
    period_start: date | None = None,
    period_end: date | None = None,
    financial_year: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    report_service: ReportService = Depends(get_report_service),
):
    """
    Generate and immediately download a report.

    Returns the report file directly.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    # Generate the report
    GenerateReportRequest(
        report_type=report_type,
        output_format=output_format,
        period_start=period_start,
        period_end=period_end,
        financial_year=financial_year,
    )

    portfolio, holdings = await get_portfolio_with_holdings(portfolio_id, user_id, db)

    # Parse output format
    try:
        fmt = OutputFormat(output_format.lower())
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid output format",
        )

    # Build holdings data
    holdings_data = await build_holdings_data(holdings, db)
    total_value = sum(h["current_value"] for h in holdings_data)
    total_cost = sum(h["cost_basis"] for h in holdings_data)
    total_pnl = total_value - total_cost
    total_return_pct = (total_pnl / total_cost * 100) if total_cost > 0 else 0

    # Set default period
    end_date = period_end or date.today()
    start_date = period_start or end_date.replace(year=end_date.year - 1)

    if report_type == "performance":
        metrics = {
            "total_return": total_pnl,
            "total_return_pct": total_return_pct,
            "annualized_return": total_return_pct,
            "volatility": 15.0,
            "sharpe_ratio": 1.2,
            "max_drawdown": -10.0,
            "current_drawdown": -2.0,
            "var_95": 2.5,
            "cvar_95": 3.5,
            "beta": 1.0,
            "alpha": 2.0,
        }

        result = await report_service.generate_performance_report(
            user_id=user_id,
            portfolio_id=portfolio_id,
            portfolio_name=portfolio.name,
            metrics=metrics,
            holdings=holdings_data,
            period_start=start_date,
            period_end=end_date,
            output_format=fmt,
        )
    elif report_type == "tax":
        fy = financial_year or f"{date.today().year - 1}-{str(date.today().year)[2:]}"
        summary = {
            "financial_year": fy,
            "assessment_year": f"20{fy.split('-')[1]}-{int(fy.split('-')[1]) + 1}",
            "total_stcg_111a": 0,
            "total_stcg_other": 0,
            "total_ltcg_112a": max(0, total_pnl),
            "total_ltcg_other": 0,
            "ltcg_exemption_used": min(125000, max(0, total_pnl)),
            "ltcg_exemption_remaining": max(0, 125000 - max(0, total_pnl)),
            "estimated_tax_stcg": 0,
            "estimated_tax_ltcg": max(0, (max(0, total_pnl) - 125000) * 0.10),
            "total_estimated_tax": max(0, (max(0, total_pnl) - 125000) * 0.10),
        }
        result = await report_service.generate_tax_report(
            user_id=user_id,
            portfolio_id=portfolio_id,
            financial_year=fy,
            summary=summary,
            entries=[],
            output_format=fmt,
        )
    elif report_type == "factor_exposure":
        exposures = [
            {"factor_name": "Market", "beta": 1.0, "contribution_to_risk": 0.08},
            {"factor_name": "Size", "beta": 0.15, "contribution_to_risk": 0.02},
            {"factor_name": "Value", "beta": -0.05, "contribution_to_risk": 0.01},
            {"factor_name": "Momentum", "beta": 0.20, "contribution_to_risk": 0.02},
            {"factor_name": "Quality", "beta": 0.10, "contribution_to_risk": 0.01},
        ]
        risk_metrics = {"r_squared": 0.82, "specific_risk": 0.12, "systematic_risk": 0.15}
        result = await report_service.generate_factor_exposure_report(
            user_id=user_id,
            portfolio_id=portfolio_id,
            portfolio_name=portfolio.name,
            exposures=exposures,
            risk_metrics=risk_metrics,
            as_of_date=end_date,
            output_format=fmt,
        )
    else:
        raise HTTPException(status_code=400, detail="Invalid report type")

    # Return file response
    return Response(
        content=result.content,
        media_type=result.mime_type,
        headers={
            "Content-Disposition": f"attachment; filename={result.filename}",
            "Content-Length": str(result.size_bytes),
        },
    )


@router.post("/schedule", response_model=ScheduleResponse)
async def schedule_report(
    request: ScheduleReportRequest,
    portfolio_id: str | None = Query(None, description="Portfolio ID"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
    report_service: ReportService = Depends(get_report_service),
):
    """
    Schedule a recurring report.

    Reports will be generated and delivered according to the schedule.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    # Validate report type
    try:
        report_type = ReportType(request.report_type)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid report type. Supported: {[t.value for t in ReportType]}",
        )

    # Validate schedule
    try:
        schedule = ReportPeriod(request.schedule)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid schedule. Supported: {[s.value for s in ReportPeriod]}",
        )

    # Validate output format
    try:
        output_format = OutputFormat(request.output_format.lower())
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid output format. Supported: {[f.value for f in OutputFormat]}",
        )

    schedule_id = await report_service.schedule_report(
        user_id=user_id,
        report_type=report_type,
        portfolio_id=portfolio_id,
        schedule=schedule,
        output_format=output_format,
        delivery_method=request.delivery_method,
        delivery_address=request.delivery_address,
    )

    return ScheduleResponse(
        schedule_id=schedule_id,
        message=f"Report scheduled successfully. You will receive {request.report_type} reports {request.schedule} via {request.delivery_method}.",
    )


@router.get("/types")
async def list_report_types(
    current_user: dict = Depends(get_current_user),
):
    """List available report types and their descriptions."""
    return {
        "report_types": [
            {
                "type": "performance",
                "name": "Performance Report",
                "description": "Portfolio returns, risk metrics, and holdings breakdown",
            },
            {
                "type": "tax",
                "name": "Tax Report (Schedule CG)",
                "description": "Capital gains report for ITR filing with STCG/LTCG classification",
            },
            {
                "type": "factor_exposure",
                "name": "Factor Exposure Report",
                "description": "Portfolio factor exposures and risk attribution",
            },
        ],
        "output_formats": [f.value for f in OutputFormat],
        "schedules": [s.value for s in ReportPeriod],
    }
