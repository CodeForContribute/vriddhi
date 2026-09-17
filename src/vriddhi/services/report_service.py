"""
Report Generation Service.

Generates PDF and HTML reports for:
- Tax reports (Schedule CG, Tax Summary)
- Portfolio performance reports
- Factor exposure reports
- Risk analytics reports

Supports multiple output formats and template customization.
"""

import json
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from uuid import uuid4

import structlog

logger = structlog.get_logger(__name__)


class ReportType(str, Enum):
    """Types of reports that can be generated."""

    TAX_SCHEDULE_CG = "tax_schedule_cg"
    TAX_SUMMARY = "tax_summary"
    PERFORMANCE = "performance"
    FACTOR_EXPOSURE = "factor_exposure"
    RISK_ANALYTICS = "risk_analytics"
    PORTFOLIO_SUMMARY = "portfolio_summary"
    HOLDINGS = "holdings"
    TRADE_HISTORY = "trade_history"


class OutputFormat(str, Enum):
    """Report output formats."""

    PDF = "pdf"
    HTML = "html"
    JSON = "json"
    CSV = "csv"
    EXCEL = "xlsx"


class ReportPeriod(str, Enum):
    """Report time periods."""

    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"
    YTD = "ytd"
    CUSTOM = "custom"


@dataclass
class ReportMetadata:
    """Metadata for generated reports."""

    report_id: str
    report_type: ReportType
    generated_at: datetime
    period_start: date | None
    period_end: date | None
    user_id: str
    portfolio_id: str | None
    parameters: dict = field(default_factory=dict)


@dataclass
class ReportResult:
    """Result of report generation."""

    metadata: ReportMetadata
    format: OutputFormat
    content: bytes
    filename: str
    mime_type: str
    size_bytes: int


@dataclass
class PerformanceMetrics:
    """Portfolio performance metrics for reports."""

    total_return: Decimal
    total_return_pct: Decimal
    annualized_return: Decimal
    volatility: Decimal
    sharpe_ratio: Decimal
    max_drawdown: Decimal
    current_drawdown: Decimal
    var_95: Decimal
    cvar_95: Decimal
    beta: Decimal
    alpha: Decimal
    information_ratio: Decimal | None
    sortino_ratio: Decimal | None
    calmar_ratio: Decimal | None


@dataclass
class TaxSummary:
    """Tax summary for reports."""

    financial_year: str
    assessment_year: str
    total_stcg_111a: Decimal
    total_stcg_other: Decimal
    total_ltcg_112a: Decimal
    total_ltcg_other: Decimal
    ltcg_exemption_used: Decimal
    ltcg_exemption_remaining: Decimal
    estimated_tax_stcg: Decimal
    estimated_tax_ltcg: Decimal
    total_estimated_tax: Decimal
    realized_gains: list[dict] = field(default_factory=list)
    unrealized_gains: list[dict] = field(default_factory=list)


class ReportTemplate:
    """Base class for report templates."""

    def __init__(self, template_name: str):
        self.template_name = template_name

    def render(self, data: dict) -> str:
        """Render the template with given data."""
        raise NotImplementedError

    def to_html(self, data: dict) -> str:
        """Render as HTML."""
        raise NotImplementedError


class HTMLReportTemplate(ReportTemplate):
    """HTML-based report template."""

    # Default styles for reports
    DEFAULT_STYLES = """
    <style>
        body { font-family: 'Segoe UI', Arial, sans-serif; margin: 40px; color: #333; }
        .report-header { border-bottom: 2px solid #1a73e8; padding-bottom: 20px; margin-bottom: 30px; }
        .report-title { font-size: 28px; font-weight: 600; color: #1a73e8; }
        .report-subtitle { font-size: 14px; color: #666; margin-top: 5px; }
        .section { margin-bottom: 30px; }
        .section-title { font-size: 18px; font-weight: 600; color: #333; border-bottom: 1px solid #ddd; padding-bottom: 10px; margin-bottom: 15px; }
        table { width: 100%; border-collapse: collapse; margin-bottom: 20px; }
        th, td { padding: 12px; text-align: left; border-bottom: 1px solid #e0e0e0; }
        th { background-color: #f5f5f5; font-weight: 600; color: #333; }
        tr:hover { background-color: #fafafa; }
        .metric-card { background: #f8f9fa; border-radius: 8px; padding: 20px; margin-bottom: 15px; }
        .metric-value { font-size: 24px; font-weight: 600; color: #1a73e8; }
        .metric-label { font-size: 12px; color: #666; text-transform: uppercase; }
        .positive { color: #0d9488; }
        .negative { color: #dc2626; }
        .neutral { color: #666; }
        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; }
        .footer { margin-top: 40px; padding-top: 20px; border-top: 1px solid #ddd; font-size: 12px; color: #888; }
        @media print { body { margin: 0; } .no-print { display: none; } }
    </style>
    """

    def render_performance_report(self, data: dict) -> str:
        """Render performance report as HTML."""
        metrics = data.get("metrics", {})
        holdings = data.get("holdings", [])
        period = data.get("period", {})

        # Format metrics
        total_return_class = "positive" if metrics.get("total_return_pct", 0) >= 0 else "negative"
        alpha_class = "positive" if metrics.get("alpha", 0) >= 0 else "negative"

        holdings_rows = ""
        for h in holdings:
            pnl_class = "positive" if h.get("pnl", 0) >= 0 else "negative"
            holdings_rows += f"""
            <tr>
                <td>{h.get('symbol', '')}</td>
                <td>{h.get('name', '')}</td>
                <td style="text-align: right;">{h.get('quantity', 0):,.0f}</td>
                <td style="text-align: right;">₹{h.get('average_cost', 0):,.2f}</td>
                <td style="text-align: right;">₹{h.get('current_price', 0):,.2f}</td>
                <td style="text-align: right;">₹{h.get('current_value', 0):,.2f}</td>
                <td style="text-align: right;" class="{pnl_class}">₹{h.get('pnl', 0):,.2f} ({h.get('pnl_pct', 0):.2f}%)</td>
                <td style="text-align: right;">{h.get('weight', 0):.2f}%</td>
            </tr>
            """

        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>Portfolio Performance Report</title>
            {self.DEFAULT_STYLES}
        </head>
        <body>
            <div class="report-header">
                <div class="report-title">Portfolio Performance Report</div>
                <div class="report-subtitle">
                    {data.get('portfolio_name', 'My Portfolio')} |
                    Period: {period.get('start', '')} to {period.get('end', '')} |
                    Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}
                </div>
            </div>

            <div class="section">
                <div class="section-title">Performance Summary</div>
                <div class="grid">
                    <div class="metric-card">
                        <div class="metric-value {total_return_class}">₹{metrics.get('total_return', 0):,.2f}</div>
                        <div class="metric-label">Total Return</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-value {total_return_class}">{metrics.get('total_return_pct', 0):.2f}%</div>
                        <div class="metric-label">Return Percentage</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-value">{metrics.get('annualized_return', 0):.2f}%</div>
                        <div class="metric-label">Annualized Return</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-value">{metrics.get('volatility', 0):.2f}%</div>
                        <div class="metric-label">Volatility (Annualized)</div>
                    </div>
                </div>
            </div>

            <div class="section">
                <div class="section-title">Risk Metrics</div>
                <div class="grid">
                    <div class="metric-card">
                        <div class="metric-value">{metrics.get('sharpe_ratio', 0):.2f}</div>
                        <div class="metric-label">Sharpe Ratio</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-value negative">{metrics.get('max_drawdown', 0):.2f}%</div>
                        <div class="metric-label">Max Drawdown</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-value">{metrics.get('var_95', 0):.2f}%</div>
                        <div class="metric-label">VaR (95%, 1-day)</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-value">{metrics.get('beta', 1):.2f}</div>
                        <div class="metric-label">Beta (vs Nifty)</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-value {alpha_class}">{metrics.get('alpha', 0):.2f}%</div>
                        <div class="metric-label">Alpha</div>
                    </div>
                </div>
            </div>

            <div class="section">
                <div class="section-title">Holdings</div>
                <table>
                    <thead>
                        <tr>
                            <th>Symbol</th>
                            <th>Name</th>
                            <th style="text-align: right;">Quantity</th>
                            <th style="text-align: right;">Avg Cost</th>
                            <th style="text-align: right;">Current Price</th>
                            <th style="text-align: right;">Current Value</th>
                            <th style="text-align: right;">P&L</th>
                            <th style="text-align: right;">Weight</th>
                        </tr>
                    </thead>
                    <tbody>
                        {holdings_rows}
                    </tbody>
                </table>
            </div>

            <div class="footer">
                <p>Generated by Vriddhi | Report ID: {data.get('report_id', '')} | This report is for informational purposes only.</p>
            </div>
        </body>
        </html>
        """

    def render_tax_report(self, data: dict) -> str:
        """Render tax summary report as HTML."""
        summary = data.get("summary", {})
        entries = data.get("entries", [])

        entries_rows = ""
        for e in entries:
            gain_class = "positive" if float(e.get("capital_gain", 0)) >= 0 else "negative"
            entries_rows += f"""
            <tr>
                <td>{e.get('symbol', '')}</td>
                <td>{e.get('section', '')}</td>
                <td style="text-align: right;">{e.get('quantity', 0):,.0f}</td>
                <td>{e.get('acquisition_date', '')}</td>
                <td>{e.get('sale_date', '')}</td>
                <td style="text-align: right;">₹{float(e.get('cost_of_acquisition', 0)):,.2f}</td>
                <td style="text-align: right;">₹{float(e.get('sale_consideration', 0)):,.2f}</td>
                <td style="text-align: right;" class="{gain_class}">₹{float(e.get('capital_gain', 0)):,.2f}</td>
                <td style="text-align: right;">₹{float(e.get('taxable_gain', 0)):,.2f}</td>
            </tr>
            """

        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>Capital Gains Tax Report</title>
            {self.DEFAULT_STYLES}
        </head>
        <body>
            <div class="report-header">
                <div class="report-title">Capital Gains Tax Report</div>
                <div class="report-subtitle">
                    Financial Year: {summary.get('financial_year', '')} |
                    Assessment Year: {summary.get('assessment_year', '')} |
                    Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}
                </div>
            </div>

            <div class="section">
                <div class="section-title">Tax Summary</div>
                <div class="grid">
                    <div class="metric-card">
                        <div class="metric-value">₹{float(summary.get('total_stcg_111a', 0)):,.2f}</div>
                        <div class="metric-label">STCG (Section 111A) @ 15%</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-value">₹{float(summary.get('total_stcg_other', 0)):,.2f}</div>
                        <div class="metric-label">STCG (Other) @ Slab Rate</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-value">₹{float(summary.get('total_ltcg_112a', 0)):,.2f}</div>
                        <div class="metric-label">LTCG (Section 112A) @ 10%</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-value">₹{float(summary.get('total_ltcg_other', 0)):,.2f}</div>
                        <div class="metric-label">LTCG (Other)</div>
                    </div>
                </div>
            </div>

            <div class="section">
                <div class="section-title">LTCG Exemption Status</div>
                <div class="grid">
                    <div class="metric-card">
                        <div class="metric-value">₹{float(summary.get('ltcg_exemption_used', 0)):,.2f}</div>
                        <div class="metric-label">Exemption Used (of ₹1.25L)</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-value positive">₹{float(summary.get('ltcg_exemption_remaining', 0)):,.2f}</div>
                        <div class="metric-label">Exemption Remaining</div>
                    </div>
                </div>
            </div>

            <div class="section">
                <div class="section-title">Estimated Tax Liability</div>
                <div class="grid">
                    <div class="metric-card">
                        <div class="metric-value">₹{float(summary.get('estimated_tax_stcg', 0)):,.2f}</div>
                        <div class="metric-label">Tax on STCG</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-value">₹{float(summary.get('estimated_tax_ltcg', 0)):,.2f}</div>
                        <div class="metric-label">Tax on LTCG</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-value negative">₹{float(summary.get('total_estimated_tax', 0)):,.2f}</div>
                        <div class="metric-label">Total Estimated Tax</div>
                    </div>
                </div>
            </div>

            <div class="section">
                <div class="section-title">Capital Gains Details (Schedule CG)</div>
                <table>
                    <thead>
                        <tr>
                            <th>Symbol</th>
                            <th>Section</th>
                            <th style="text-align: right;">Qty</th>
                            <th>Acquired</th>
                            <th>Sold</th>
                            <th style="text-align: right;">Cost</th>
                            <th style="text-align: right;">Sale Value</th>
                            <th style="text-align: right;">Gain/Loss</th>
                            <th style="text-align: right;">Taxable</th>
                        </tr>
                    </thead>
                    <tbody>
                        {entries_rows if entries_rows else '<tr><td colspan="9" style="text-align: center;">No capital gains events this year</td></tr>'}
                    </tbody>
                </table>
            </div>

            <div class="footer">
                <p>Generated by Vriddhi | This is an estimate for planning purposes only. Consult a tax professional for actual filing.</p>
            </div>
        </body>
        </html>
        """

    def render_factor_exposure_report(self, data: dict) -> str:
        """Render factor exposure report as HTML."""
        exposures = data.get("exposures", [])
        risk_metrics = data.get("risk_metrics", {})

        exposure_rows = ""
        for e in exposures:
            beta = float(e.get("beta", 0))
            beta_class = "positive" if beta > 0 else "negative" if beta < 0 else "neutral"
            exposure_rows += f"""
            <tr>
                <td>{e.get('factor_name', '')}</td>
                <td style="text-align: right;" class="{beta_class}">{beta:.4f}</td>
                <td style="text-align: right;">{float(e.get('contribution_to_risk', 0)):.4f}</td>
                <td style="text-align: right;">{e.get('factor_return_1m', 'N/A')}</td>
            </tr>
            """

        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>Factor Exposure Report</title>
            {self.DEFAULT_STYLES}
        </head>
        <body>
            <div class="report-header">
                <div class="report-title">Factor Exposure Report</div>
                <div class="report-subtitle">
                    {data.get('portfolio_name', 'My Portfolio')} |
                    As of: {data.get('as_of_date', '')} |
                    Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}
                </div>
            </div>

            <div class="section">
                <div class="section-title">Risk Attribution</div>
                <div class="grid">
                    <div class="metric-card">
                        <div class="metric-value">{float(risk_metrics.get('r_squared', 0)) * 100:.1f}%</div>
                        <div class="metric-label">R² (Factor Explanation)</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-value">{float(risk_metrics.get('specific_risk', 0)) * 100:.2f}%</div>
                        <div class="metric-label">Specific Risk (Idiosyncratic)</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-value">{float(risk_metrics.get('systematic_risk', 0)) * 100:.2f}%</div>
                        <div class="metric-label">Systematic Risk</div>
                    </div>
                </div>
            </div>

            <div class="section">
                <div class="section-title">Factor Exposures (Indian Factor Model - 11 Factors)</div>
                <table>
                    <thead>
                        <tr>
                            <th>Factor</th>
                            <th style="text-align: right;">Beta (Exposure)</th>
                            <th style="text-align: right;">Risk Contribution</th>
                            <th style="text-align: right;">1M Factor Return</th>
                        </tr>
                    </thead>
                    <tbody>
                        {exposure_rows}
                    </tbody>
                </table>
            </div>

            <div class="section">
                <div class="section-title">Interpretation Guide</div>
                <ul>
                    <li><strong>Market:</strong> Exposure to broad market movements (Nifty 50)</li>
                    <li><strong>Size:</strong> Tilt towards small-cap (+) or large-cap (-) stocks</li>
                    <li><strong>Value:</strong> Exposure to value stocks (high book-to-market ratio)</li>
                    <li><strong>Momentum:</strong> Exposure to stocks with recent strong performance</li>
                    <li><strong>Quality:</strong> Exposure to profitable, stable companies</li>
                    <li><strong>Low Volatility:</strong> Tilt towards low-volatility stocks</li>
                </ul>
            </div>

            <div class="footer">
                <p>Generated by Vriddhi | Factor data based on Indian equity factor model</p>
            </div>
        </body>
        </html>
        """


class ReportService:
    """
    Service for generating portfolio reports.

    Supports multiple report types and output formats.
    """

    def __init__(self):
        self.template = HTMLReportTemplate("default")
        self._report_cache: dict[str, ReportResult] = {}

    async def generate_performance_report(
        self,
        user_id: str,
        portfolio_id: str,
        portfolio_name: str,
        metrics: dict,
        holdings: list[dict],
        period_start: date,
        period_end: date,
        output_format: OutputFormat = OutputFormat.HTML,
    ) -> ReportResult:
        """
        Generate a portfolio performance report.

        Args:
            user_id: User ID
            portfolio_id: Portfolio ID
            portfolio_name: Portfolio name
            metrics: Performance metrics dict
            holdings: List of holdings with P&L data
            period_start: Report period start date
            period_end: Report period end date
            output_format: Output format (HTML, PDF, JSON)

        Returns:
            ReportResult with generated report
        """
        report_id = str(uuid4())

        metadata = ReportMetadata(
            report_id=report_id,
            report_type=ReportType.PERFORMANCE,
            generated_at=datetime.now(),
            period_start=period_start,
            period_end=period_end,
            user_id=user_id,
            portfolio_id=portfolio_id,
        )

        data = {
            "report_id": report_id,
            "portfolio_name": portfolio_name,
            "metrics": metrics,
            "holdings": holdings,
            "period": {
                "start": period_start.isoformat(),
                "end": period_end.isoformat(),
            },
        }

        if output_format == OutputFormat.HTML:
            content = self.template.render_performance_report(data).encode("utf-8")
            mime_type = "text/html"
            filename = f"performance_report_{portfolio_id}_{period_end.isoformat()}.html"
        elif output_format == OutputFormat.JSON:
            content = json.dumps(data, indent=2, default=str).encode("utf-8")
            mime_type = "application/json"
            filename = f"performance_report_{portfolio_id}_{period_end.isoformat()}.json"
        elif output_format == OutputFormat.PDF:
            # Generate HTML first, then convert to PDF
            html_content = self.template.render_performance_report(data)
            content = await self._html_to_pdf(html_content)
            mime_type = "application/pdf"
            filename = f"performance_report_{portfolio_id}_{period_end.isoformat()}.pdf"
        else:
            raise ValueError(f"Unsupported output format: {output_format}")

        result = ReportResult(
            metadata=metadata,
            format=output_format,
            content=content,
            filename=filename,
            mime_type=mime_type,
            size_bytes=len(content),
        )

        logger.info(
            "performance_report_generated",
            report_id=report_id,
            portfolio_id=portfolio_id,
            format=output_format.value,
            size_bytes=len(content),
        )

        return result

    async def generate_tax_report(
        self,
        user_id: str,
        portfolio_id: str | None,
        financial_year: str,
        summary: dict,
        entries: list[dict],
        output_format: OutputFormat = OutputFormat.HTML,
    ) -> ReportResult:
        """
        Generate a capital gains tax report.

        Args:
            user_id: User ID
            portfolio_id: Portfolio ID (optional, can be for all portfolios)
            financial_year: Financial year (e.g., "2024-25")
            summary: Tax summary data
            entries: Capital gains entries
            output_format: Output format

        Returns:
            ReportResult with generated report
        """
        report_id = str(uuid4())

        # Parse financial year to get dates
        fy_parts = financial_year.split("-")
        fy_start = date(int(f"20{fy_parts[0]}" if len(fy_parts[0]) == 2 else fy_parts[0]), 4, 1)
        fy_end = date(int(f"20{fy_parts[1]}" if len(fy_parts[1]) == 2 else fy_parts[1]), 3, 31)

        metadata = ReportMetadata(
            report_id=report_id,
            report_type=ReportType.TAX_SCHEDULE_CG,
            generated_at=datetime.now(),
            period_start=fy_start,
            period_end=fy_end,
            user_id=user_id,
            portfolio_id=portfolio_id,
            parameters={"financial_year": financial_year},
        )

        data = {
            "report_id": report_id,
            "summary": summary,
            "entries": entries,
        }

        if output_format == OutputFormat.HTML:
            content = self.template.render_tax_report(data).encode("utf-8")
            mime_type = "text/html"
            filename = f"tax_report_FY{financial_year}.html"
        elif output_format == OutputFormat.JSON:
            content = json.dumps(data, indent=2, default=str).encode("utf-8")
            mime_type = "application/json"
            filename = f"tax_report_FY{financial_year}.json"
        elif output_format == OutputFormat.PDF:
            html_content = self.template.render_tax_report(data)
            content = await self._html_to_pdf(html_content)
            mime_type = "application/pdf"
            filename = f"tax_report_FY{financial_year}.pdf"
        else:
            raise ValueError(f"Unsupported output format: {output_format}")

        result = ReportResult(
            metadata=metadata,
            format=output_format,
            content=content,
            filename=filename,
            mime_type=mime_type,
            size_bytes=len(content),
        )

        logger.info(
            "tax_report_generated",
            report_id=report_id,
            financial_year=financial_year,
            format=output_format.value,
        )

        return result

    async def generate_factor_exposure_report(
        self,
        user_id: str,
        portfolio_id: str,
        portfolio_name: str,
        exposures: list[dict],
        risk_metrics: dict,
        as_of_date: date,
        output_format: OutputFormat = OutputFormat.HTML,
    ) -> ReportResult:
        """
        Generate a factor exposure report.

        Args:
            user_id: User ID
            portfolio_id: Portfolio ID
            portfolio_name: Portfolio name
            exposures: Factor exposure data
            risk_metrics: Risk metrics (r_squared, specific_risk, etc.)
            as_of_date: Report date
            output_format: Output format

        Returns:
            ReportResult with generated report
        """
        report_id = str(uuid4())

        metadata = ReportMetadata(
            report_id=report_id,
            report_type=ReportType.FACTOR_EXPOSURE,
            generated_at=datetime.now(),
            period_start=None,
            period_end=as_of_date,
            user_id=user_id,
            portfolio_id=portfolio_id,
        )

        data = {
            "report_id": report_id,
            "portfolio_name": portfolio_name,
            "exposures": exposures,
            "risk_metrics": risk_metrics,
            "as_of_date": as_of_date.isoformat(),
        }

        if output_format == OutputFormat.HTML:
            content = self.template.render_factor_exposure_report(data).encode("utf-8")
            mime_type = "text/html"
            filename = f"factor_exposure_{portfolio_id}_{as_of_date.isoformat()}.html"
        elif output_format == OutputFormat.JSON:
            content = json.dumps(data, indent=2, default=str).encode("utf-8")
            mime_type = "application/json"
            filename = f"factor_exposure_{portfolio_id}_{as_of_date.isoformat()}.json"
        elif output_format == OutputFormat.PDF:
            html_content = self.template.render_factor_exposure_report(data)
            content = await self._html_to_pdf(html_content)
            mime_type = "application/pdf"
            filename = f"factor_exposure_{portfolio_id}_{as_of_date.isoformat()}.pdf"
        else:
            raise ValueError(f"Unsupported output format: {output_format}")

        result = ReportResult(
            metadata=metadata,
            format=output_format,
            content=content,
            filename=filename,
            mime_type=mime_type,
            size_bytes=len(content),
        )

        logger.info(
            "factor_exposure_report_generated",
            report_id=report_id,
            portfolio_id=portfolio_id,
            format=output_format.value,
        )

        return result

    async def _html_to_pdf(self, html_content: str) -> bytes:
        """
        Convert HTML to PDF.

        Uses weasyprint if available, otherwise returns HTML with a note.
        """
        try:
            from weasyprint import HTML

            pdf_bytes = HTML(string=html_content).write_pdf()
            return pdf_bytes
        except ImportError:
            logger.warning(
                "weasyprint_not_available",
                message="PDF generation requires weasyprint. Returning HTML content.",
            )
            # Return HTML with PDF header note
            pdf_note = """
            <!-- PDF Generation Note: Install weasyprint for PDF output -->
            <!-- pip install weasyprint -->
            """
            return (pdf_note + html_content).encode("utf-8")
        except Exception as e:
            logger.error("pdf_generation_failed", error=str(e))
            # Return HTML as fallback
            return html_content.encode("utf-8")

    async def generate_holdings_excel(
        self,
        user_id: str,
        portfolio_id: str,
        portfolio_name: str,
        holdings: list[dict],
        summary: dict | None = None,
    ) -> ReportResult:
        """
        Generate holdings report as Excel file.

        Args:
            user_id: User ID
            portfolio_id: Portfolio ID
            portfolio_name: Portfolio name
            holdings: List of holdings with valuation data
            summary: Portfolio summary data

        Returns:
            ReportResult with Excel file
        """
        try:
            from io import BytesIO

            from openpyxl import Workbook
            from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
            from openpyxl.utils import get_column_letter

            report_id = str(uuid4())

            # Create workbook
            wb = Workbook()

            # Holdings sheet
            ws = wb.active
            ws.title = "Holdings"

            # Header styling
            header_font = Font(bold=True, color="FFFFFF")
            header_fill = PatternFill(start_color="1a73e8", end_color="1a73e8", fill_type="solid")
            header_align = Alignment(horizontal="center", vertical="center")
            thin_border = Border(
                left=Side(style="thin"),
                right=Side(style="thin"),
                top=Side(style="thin"),
                bottom=Side(style="thin"),
            )

            # Title row
            ws.merge_cells("A1:I1")
            ws["A1"] = f"Holdings Report - {portfolio_name}"
            ws["A1"].font = Font(bold=True, size=14)
            ws["A1"].alignment = Alignment(horizontal="center")

            # Date row
            ws.merge_cells("A2:I2")
            ws["A2"] = f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
            ws["A2"].alignment = Alignment(horizontal="center")

            # Summary row if available
            row_start = 4
            if summary:
                ws["A4"] = "Total Value:"
                ws["B4"] = f"₹{summary.get('total_value', 0):,.2f}"
                ws["C4"] = "Total Cost:"
                ws["D4"] = f"₹{summary.get('total_cost', 0):,.2f}"
                ws["E4"] = "Unrealized Gain:"
                ws["F4"] = f"₹{summary.get('total_gain', 0):,.2f}"
                ws["G4"] = "Day Change:"
                ws["H4"] = f"₹{summary.get('day_change', 0):,.2f}"
                for col in ["A", "C", "E", "G"]:
                    ws[f"{col}4"].font = Font(bold=True)
                row_start = 6

            # Headers
            headers = [
                "Symbol",
                "Name",
                "Quantity",
                "Avg Cost",
                "Current Price",
                "Current Value",
                "P&L",
                "P&L %",
                "Weight %",
            ]
            for col, header in enumerate(headers, 1):
                cell = ws.cell(row=row_start, column=col, value=header)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = header_align
                cell.border = thin_border

            # Data rows
            positive_fill = PatternFill(start_color="d4edda", end_color="d4edda", fill_type="solid")
            negative_fill = PatternFill(start_color="f8d7da", end_color="f8d7da", fill_type="solid")

            for i, holding in enumerate(holdings, row_start + 1):
                pnl = float(holding.get("pnl", 0) or holding.get("unrealized_gain", 0) or 0)
                pnl_pct = float(
                    holding.get("pnl_pct", 0) or holding.get("unrealized_gain_pct", 0) or 0
                )

                row_data = [
                    holding.get("symbol", ""),
                    holding.get("name", ""),
                    float(holding.get("quantity", 0)),
                    float(holding.get("average_cost", 0)),
                    float(holding.get("current_price", 0)),
                    float(holding.get("current_value", 0)),
                    pnl,
                    pnl_pct,
                    float(holding.get("weight", 0) or holding.get("current_weight", 0) or 0) * 100,
                ]

                for col, value in enumerate(row_data, 1):
                    cell = ws.cell(row=i, column=col, value=value)
                    cell.border = thin_border

                    # Format numbers
                    if col in [3]:  # Quantity
                        cell.number_format = "#,##0"
                    elif col in [4, 5, 6, 7]:  # Money columns
                        cell.number_format = "₹#,##0.00"
                    elif col in [8, 9]:  # Percentage columns
                        cell.number_format = "0.00%"
                        cell.value = value / 100 if value else 0

                # Color code P&L columns
                pnl_cell = ws.cell(row=i, column=7)
                pnl_pct_cell = ws.cell(row=i, column=8)
                if pnl >= 0:
                    pnl_cell.fill = positive_fill
                    pnl_pct_cell.fill = positive_fill
                else:
                    pnl_cell.fill = negative_fill
                    pnl_pct_cell.fill = negative_fill

            # Auto-adjust column widths
            for col in range(1, len(headers) + 1):
                ws.column_dimensions[get_column_letter(col)].width = 15

            # Symbol and Name columns wider
            ws.column_dimensions["A"].width = 12
            ws.column_dimensions["B"].width = 30

            # Save to bytes
            output = BytesIO()
            wb.save(output)
            content = output.getvalue()

            metadata = ReportMetadata(
                report_id=report_id,
                report_type=ReportType.HOLDINGS,
                generated_at=datetime.now(),
                period_start=None,
                period_end=None,
                user_id=user_id,
                portfolio_id=portfolio_id,
            )

            logger.info(
                "holdings_excel_generated",
                report_id=report_id,
                portfolio_id=portfolio_id,
                holdings_count=len(holdings),
            )

            return ReportResult(
                metadata=metadata,
                format=OutputFormat.EXCEL,
                content=content,
                filename=f"holdings_{portfolio_name}_{datetime.now().strftime('%Y%m%d')}.xlsx",
                mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                size_bytes=len(content),
            )

        except ImportError:
            logger.error("openpyxl_not_installed", message="Excel generation requires openpyxl")
            raise ValueError(
                "Excel generation requires openpyxl. Install with: pip install openpyxl"
            )

    async def generate_tax_excel(
        self,
        user_id: str,
        portfolio_id: str | None,
        financial_year: str,
        summary: dict,
        entries: list[dict],
    ) -> ReportResult:
        """
        Generate tax report as Excel file.

        Args:
            user_id: User ID
            portfolio_id: Portfolio ID (optional)
            financial_year: Financial year (e.g., "2024-25")
            summary: Tax summary data
            entries: Capital gains entries

        Returns:
            ReportResult with Excel file
        """
        try:
            from io import BytesIO

            from openpyxl import Workbook
            from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
            from openpyxl.utils import get_column_letter

            report_id = str(uuid4())

            wb = Workbook()

            # Summary sheet
            ws_summary = wb.active
            ws_summary.title = "Tax Summary"

            header_font = Font(bold=True, color="FFFFFF")
            header_fill = PatternFill(start_color="1a73e8", end_color="1a73e8", fill_type="solid")
            thin_border = Border(
                left=Side(style="thin"),
                right=Side(style="thin"),
                top=Side(style="thin"),
                bottom=Side(style="thin"),
            )

            # Title
            ws_summary.merge_cells("A1:D1")
            ws_summary["A1"] = f"Capital Gains Tax Report - FY {financial_year}"
            ws_summary["A1"].font = Font(bold=True, size=14)
            ws_summary["A1"].alignment = Alignment(horizontal="center")

            ws_summary["A2"] = f"Assessment Year: {summary.get('assessment_year', '')}"
            ws_summary["A3"] = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}"

            # Summary table
            summary_data = [
                ("Category", "Amount (₹)", "Tax Rate", "Estimated Tax (₹)"),
                (
                    "STCG (Section 111A)",
                    float(summary.get("total_stcg_111a", 0)),
                    "15%",
                    float(summary.get("total_stcg_111a", 0)) * 0.15,
                ),
                (
                    "STCG (Other)",
                    float(summary.get("total_stcg_other", 0)),
                    "Slab Rate",
                    float(summary.get("total_stcg_other", 0)) * 0.30,
                ),
                (
                    "LTCG (Section 112A)",
                    float(summary.get("total_ltcg_112a", 0)),
                    "10%",
                    float(summary.get("total_ltcg_112a", 0)) * 0.10,
                ),
                (
                    "LTCG (Other)",
                    float(summary.get("total_ltcg_other", 0)),
                    "20%",
                    float(summary.get("total_ltcg_other", 0)) * 0.20,
                ),
            ]

            for row_idx, row_data in enumerate(summary_data, 5):
                for col_idx, value in enumerate(row_data, 1):
                    cell = ws_summary.cell(row=row_idx, column=col_idx, value=value)
                    cell.border = thin_border
                    if row_idx == 5:
                        cell.font = header_font
                        cell.fill = header_fill
                    elif col_idx in [2, 4]:
                        cell.number_format = "₹#,##0.00"

            # LTCG Exemption info
            ws_summary["A11"] = "LTCG Exemption (Section 112A)"
            ws_summary["A11"].font = Font(bold=True)
            ws_summary["A12"] = "Exemption Limit:"
            ws_summary["B12"] = 125000
            ws_summary["B12"].number_format = "₹#,##0"
            ws_summary["A13"] = "Exemption Used:"
            ws_summary["B13"] = float(summary.get("ltcg_exemption_used", 0))
            ws_summary["B13"].number_format = "₹#,##0"
            ws_summary["A14"] = "Remaining:"
            ws_summary["B14"] = float(summary.get("ltcg_exemption_remaining", 125000))
            ws_summary["B14"].number_format = "₹#,##0"

            # Total estimated tax
            ws_summary["A16"] = "Total Estimated Tax:"
            ws_summary["A16"].font = Font(bold=True, size=12)
            ws_summary["B16"] = float(summary.get("total_estimated_tax", 0))
            ws_summary["B16"].font = Font(bold=True, size=12)
            ws_summary["B16"].number_format = "₹#,##0.00"

            # Schedule CG sheet
            ws_cg = wb.create_sheet("Schedule CG")

            headers = [
                "Symbol",
                "Section",
                "Qty",
                "Acquisition Date",
                "Sale Date",
                "Cost of Acquisition",
                "Sale Value",
                "Capital Gain",
                "Taxable Gain",
            ]

            for col, header in enumerate(headers, 1):
                cell = ws_cg.cell(row=1, column=col, value=header)
                cell.font = header_font
                cell.fill = header_fill
                cell.border = thin_border

            for row_idx, entry in enumerate(entries, 2):
                row_data = [
                    entry.get("symbol", ""),
                    entry.get("section", ""),
                    float(entry.get("quantity", 0)),
                    entry.get("acquisition_date", ""),
                    entry.get("sale_date", ""),
                    float(entry.get("cost_of_acquisition", 0)),
                    float(entry.get("sale_consideration", 0)),
                    float(entry.get("capital_gain", 0)),
                    float(entry.get("taxable_gain", 0)),
                ]

                for col_idx, value in enumerate(row_data, 1):
                    cell = ws_cg.cell(row=row_idx, column=col_idx, value=value)
                    cell.border = thin_border
                    if col_idx in [6, 7, 8, 9]:
                        cell.number_format = "₹#,##0.00"

            # Adjust column widths
            for ws in [ws_summary, ws_cg]:
                for col in range(1, 10):
                    ws.column_dimensions[get_column_letter(col)].width = 15

            # Save
            output = BytesIO()
            wb.save(output)
            content = output.getvalue()

            metadata = ReportMetadata(
                report_id=report_id,
                report_type=ReportType.TAX_SCHEDULE_CG,
                generated_at=datetime.now(),
                period_start=None,
                period_end=None,
                user_id=user_id,
                portfolio_id=portfolio_id,
                parameters={"financial_year": financial_year},
            )

            logger.info(
                "tax_excel_generated",
                report_id=report_id,
                financial_year=financial_year,
                entries_count=len(entries),
            )

            return ReportResult(
                metadata=metadata,
                format=OutputFormat.EXCEL,
                content=content,
                filename=f"tax_report_FY{financial_year}.xlsx",
                mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                size_bytes=len(content),
            )

        except ImportError:
            logger.error("openpyxl_not_installed", message="Excel generation requires openpyxl")
            raise ValueError(
                "Excel generation requires openpyxl. Install with: pip install openpyxl"
            )

    async def schedule_report(
        self,
        user_id: str,
        report_type: ReportType,
        portfolio_id: str | None,
        schedule: ReportPeriod,
        output_format: OutputFormat,
        delivery_method: str,
        delivery_address: str,
    ) -> str:
        """
        Schedule a recurring report.

        Args:
            user_id: User ID
            report_type: Type of report
            portfolio_id: Portfolio ID
            schedule: How often to generate
            output_format: Output format
            delivery_method: "email" or "notification"
            delivery_address: Email address or notification endpoint

        Returns:
            Schedule ID
        """
        schedule_id = str(uuid4())

        # In production, this would create a database entry and
        # register with a task scheduler (e.g., Celery beat)

        logger.info(
            "report_scheduled",
            schedule_id=schedule_id,
            user_id=user_id,
            report_type=report_type.value,
            schedule=schedule.value,
            delivery_method=delivery_method,
        )

        return schedule_id

    async def get_report(self, report_id: str) -> ReportResult | None:
        """Get a previously generated report from cache."""
        return self._report_cache.get(report_id)

    async def list_reports(
        self,
        user_id: str,
        report_type: ReportType | None = None,
        limit: int = 10,
    ) -> list[ReportMetadata]:
        """List recent reports for a user."""
        # In production, this would query from database
        reports = [
            r.metadata
            for r in self._report_cache.values()
            if r.metadata.user_id == user_id
            and (report_type is None or r.metadata.report_type == report_type)
        ]
        return reports[:limit]


# Singleton instance
_report_service: ReportService | None = None


def get_report_service() -> ReportService:
    """Get the report service singleton."""
    global _report_service
    if _report_service is None:
        _report_service = ReportService()
    return _report_service
