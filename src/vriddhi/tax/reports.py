"""
Schedule CG Report Generator for ITR Filing.

Generates capital gains reports in formats suitable for Indian
Income Tax Return (ITR) filing, specifically Schedule CG.

Schedule CG Structure (ITR-2/ITR-3):
- Part A: Short-term capital gains
  - A1: From sale of equity shares (STT paid) - Section 111A
  - A2: From sale of other assets
- Part B: Long-term capital gains
  - B1: From sale of land/building
  - B2: From sale of bonds/debentures
  - B3: From sale of listed securities (other than B1, B2)
  - B4: From sale of equity shares (STT paid) - Section 112A
"""

import json
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum

import structlog

from vriddhi.tax import rules
from vriddhi.tax.lot_tracker import TaxEvent

logger = structlog.get_logger(__name__)


class ScheduleCGSection(Enum):
    """Schedule CG sections for ITR."""

    # Short-term gains
    STCG_111A = "A1"  # Equity shares where STT paid (s.111A / s.196)
    STCG_OTHER = "A2"  # Other short-term assets (slab rate)

    # Long-term gains
    LTCG_LAND_BUILDING = "B1"  # Land/building
    LTCG_BONDS = "B2"  # Bonds/debentures
    LTCG_LISTED_OTHER = "B3"  # Listed securities (other than equity)
    LTCG_112A = "B4"  # Equity shares where STT paid (s.112A / s.198)


@dataclass
class CapitalGainsEntry:
    """Single entry in capital gains schedule."""

    section: ScheduleCGSection
    description: str
    security_type: str
    symbol: str
    isin: str | None
    quantity: Decimal
    acquisition_date: date
    sale_date: date
    cost_of_acquisition: Decimal
    indexed_cost: Decimal | None
    sale_consideration: Decimal
    expenses: Decimal
    capital_gain: Decimal
    exemption_claimed: Decimal
    taxable_gain: Decimal
    grandfathering_applied: bool
    jan_31_2018_fmv: Decimal | None

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "section": self.section.value,
            "description": self.description,
            "security_type": self.security_type,
            "symbol": self.symbol,
            "isin": self.isin,
            "quantity": str(self.quantity),
            "acquisition_date": self.acquisition_date.isoformat(),
            "sale_date": self.sale_date.isoformat(),
            "cost_of_acquisition": str(self.cost_of_acquisition),
            "indexed_cost": str(self.indexed_cost) if self.indexed_cost else None,
            "sale_consideration": str(self.sale_consideration),
            "expenses": str(self.expenses),
            "capital_gain": str(self.capital_gain),
            "exemption_claimed": str(self.exemption_claimed),
            "taxable_gain": str(self.taxable_gain),
            "grandfathering_applied": self.grandfathering_applied,
            "jan_31_2018_fmv": str(self.jan_31_2018_fmv) if self.jan_31_2018_fmv else None,
        }


@dataclass
class CapitalGainsReport:
    """Complete capital gains report for a financial year."""

    financial_year: str
    assessment_year: str
    pan: str | None
    name: str | None
    entries: list[CapitalGainsEntry] = field(default_factory=list)

    # Section totals
    stcg_111a_total: Decimal = Decimal("0")
    stcg_other_total: Decimal = Decimal("0")
    ltcg_112a_total: Decimal = Decimal("0")
    ltcg_112a_exemption: Decimal = Decimal("0")
    ltcg_other_total: Decimal = Decimal("0")

    # Summary
    total_stcg: Decimal = Decimal("0")
    total_ltcg: Decimal = Decimal("0")
    total_gains: Decimal = Decimal("0")
    total_losses: Decimal = Decimal("0")
    net_capital_gains: Decimal = Decimal("0")

    def add_entry(self, entry: CapitalGainsEntry) -> None:
        """Add an entry and update totals."""
        self.entries.append(entry)
        self._update_totals()

    def _update_totals(self) -> None:
        """Recalculate totals from entries."""
        self.stcg_111a_total = sum(
            e.taxable_gain for e in self.entries if e.section == ScheduleCGSection.STCG_111A
        )
        self.stcg_other_total = sum(
            e.taxable_gain for e in self.entries if e.section == ScheduleCGSection.STCG_OTHER
        )
        self.ltcg_112a_total = sum(
            e.capital_gain for e in self.entries if e.section == ScheduleCGSection.LTCG_112A
        )
        self.ltcg_112a_exemption = sum(
            e.exemption_claimed for e in self.entries if e.section == ScheduleCGSection.LTCG_112A
        )
        self.ltcg_other_total = sum(
            e.taxable_gain
            for e in self.entries
            if e.section
            in {
                ScheduleCGSection.LTCG_LAND_BUILDING,
                ScheduleCGSection.LTCG_BONDS,
                ScheduleCGSection.LTCG_LISTED_OTHER,
            }
        )

        self.total_stcg = self.stcg_111a_total + self.stcg_other_total
        ltcg_112a_taxable = max(self.ltcg_112a_total - self.ltcg_112a_exemption, Decimal("0"))
        self.total_ltcg = ltcg_112a_taxable + self.ltcg_other_total

        # Calculate gains and losses separately
        self.total_gains = sum(e.taxable_gain for e in self.entries if e.taxable_gain > 0)
        self.total_losses = abs(sum(e.taxable_gain for e in self.entries if e.taxable_gain < 0))

        self.net_capital_gains = self.total_stcg + self.total_ltcg

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "financial_year": self.financial_year,
            "assessment_year": self.assessment_year,
            "pan": self.pan,
            "name": self.name,
            "sections": {
                "A1_STCG_111A": str(self.stcg_111a_total),
                "A2_STCG_Other": str(self.stcg_other_total),
                "B4_LTCG_112A": str(self.ltcg_112a_total),
                "B4_LTCG_112A_Exemption": str(self.ltcg_112a_exemption),
                "B_Other_LTCG": str(self.ltcg_other_total),
            },
            "summary": {
                "total_stcg": str(self.total_stcg),
                "total_ltcg": str(self.total_ltcg),
                "total_gains": str(self.total_gains),
                "total_losses": str(self.total_losses),
                "net_capital_gains": str(self.net_capital_gains),
            },
            "entries": [e.to_dict() for e in self.entries],
            "entry_count": len(self.entries),
        }

    def to_json(self, indent: int = 2) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), indent=indent)


class ScheduleCGGenerator:
    """
    Generator for Schedule CG reports.

    Creates ITR-compatible capital gains reports from tax events.
    """

    # Cost Inflation Index (CII) for indexation
    # https://incometaxindia.gov.in/charts%20%20tables/cost-inflation-index.htm
    CII_INDEX = {
        "2001-02": 100,
        "2002-03": 105,
        "2003-04": 109,
        "2004-05": 113,
        "2005-06": 117,
        "2006-07": 122,
        "2007-08": 129,
        "2008-09": 137,
        "2009-10": 148,
        "2010-11": 167,
        "2011-12": 184,
        "2012-13": 200,
        "2013-14": 220,
        "2014-15": 240,
        "2015-16": 254,
        "2016-17": 264,
        "2017-18": 272,
        "2018-19": 280,
        "2019-20": 289,
        "2020-21": 301,
        "2021-22": 317,
        "2022-23": 331,
        "2023-24": 348,
        "2024-25": 363,
    }

    def __init__(
        self,
        financial_year: str = "2024-25",
        ltcg_exemption: Decimal | None = None,
    ):
        """
        Initialize generator.

        Args:
            financial_year: Financial year (e.g., "2024-25")
            ltcg_exemption: Override default LTCG exemption
        """
        self.financial_year = financial_year
        self.assessment_year = self._get_assessment_year(financial_year)
        self._exemption_override = ltcg_exemption
        self.ltcg_exemption = ltcg_exemption or self._default_exemption()
        self.ltcg_exemption_used = Decimal("0")
        self.logger = logger.bind(component="ScheduleCGGenerator")

    def _fy_end_date(self) -> date:
        """Last day (31 March) of this report's financial year."""
        parts = self.financial_year.split("-")
        end_year = int(parts[1]) if len(parts) == 2 else int(parts[0]) + 1
        if end_year < 100:
            end_year += 2000
        return date(end_year, 3, 31)

    def _default_exemption(self) -> Decimal:
        """
        Statutory LTCG exemption for this financial year.

        Resolved at the financial year end. Where a year spans a change in the
        limit (FY 2024-25 spans 2024-07-23), the exemption is an annual
        allowance, so the limit in force at year end governs.
        """
        return rules.equity_ltcg_exemption(self._fy_end_date())

    def _get_assessment_year(self, fy: str) -> str:
        """Get assessment year from financial year."""
        parts = fy.split("-")
        if len(parts) == 2:
            end_year = int(parts[1])
            if end_year < 100:
                end_year += 2000
            return f"{end_year}-{end_year + 1 - 2000:02d}"
        return fy

    def generate_report(
        self,
        tax_events: list[TaxEvent],
        pan: str | None = None,
        name: str | None = None,
    ) -> CapitalGainsReport:
        """
        Generate Schedule CG report from tax events.

        Args:
            tax_events: List of tax events for the financial year
            pan: PAN number
            name: Taxpayer name

        Returns:
            CapitalGainsReport
        """
        report = CapitalGainsReport(
            financial_year=self.financial_year,
            assessment_year=self.assessment_year,
            pan=pan,
            name=name,
        )

        # Sort chronologically, then by scrip. Order matters: the annual LTCG
        # exemption is consumed in sequence, so the same events in a different
        # order would allocate it differently.
        sale_events = sorted(tax_events, key=lambda e: (e.sale_date, e.symbol))

        # Reset exemption tracking
        self.ltcg_exemption_used = Decimal("0")

        for event in sale_events:
            entry = self._create_entry(event)
            report.add_entry(entry)

        self.logger.info(
            "schedule_cg_generated",
            fy=self.financial_year,
            entries=len(report.entries),
            stcg=str(report.total_stcg),
            ltcg=str(report.total_ltcg),
        )

        return report

    def _create_entry(self, event: TaxEvent) -> CapitalGainsEntry:
        """Create Schedule CG entry from tax event."""
        # Determine section
        section = self._determine_section(event)

        # Calculate exemption for LTCG 112A
        exemption = Decimal("0")
        taxable_gain = event.gain_loss

        if section == ScheduleCGSection.LTCG_112A and event.gain_loss > 0:
            remaining_exemption = self.ltcg_exemption - self.ltcg_exemption_used
            exemption = min(event.gain_loss, remaining_exemption)
            taxable_gain = event.gain_loss - exemption
            self.ltcg_exemption_used += exemption

        return CapitalGainsEntry(
            section=section,
            description=f"Sale of {event.quantity_sold} units of {event.symbol}".strip(),
            security_type=self._get_security_type_desc(event),
            symbol=event.symbol,
            isin=event.isin,
            quantity=event.quantity_sold,
            acquisition_date=event.effective_acquisition_date,
            sale_date=event.sale_date,
            cost_of_acquisition=event.cost_basis_used,
            indexed_cost=event.indexed_cost,
            sale_consideration=event.sale_proceeds,
            expenses=event.expenses,
            capital_gain=event.gain_loss,
            exemption_claimed=exemption,
            taxable_gain=taxable_gain,
            grandfathering_applied=event.grandfathering_applied,
            jan_31_2018_fmv=event.jan_31_2018_fmv,
        )

    def _determine_section(self, event: TaxEvent) -> ScheduleCGSection:
        """Determine Schedule CG section for a tax event."""
        # Equity with STT
        if event.is_ltcg:
            return ScheduleCGSection.LTCG_112A
        else:
            return ScheduleCGSection.STCG_111A

    def _get_security_type_desc(self, event: TaxEvent) -> str:
        """Get security type description for ITR."""
        if event.is_ltcg:
            return "Listed Equity Shares (STT paid)"
        return "Listed Equity Shares (STT paid)"

    def get_indexed_cost(
        self,
        original_cost: Decimal,
        acquisition_fy: str,
        sale_fy: str,
    ) -> Decimal:
        """
        Calculate indexed cost of acquisition.

        Used for debt funds purchased before Apr 2023.

        Args:
            original_cost: Original purchase cost
            acquisition_fy: Financial year of acquisition
            sale_fy: Financial year of sale

        Returns:
            Indexed cost
        """
        acq_cii = self.CII_INDEX.get(acquisition_fy, 100)
        sale_cii = self.CII_INDEX.get(sale_fy, 363)

        indexed_cost = original_cost * Decimal(str(sale_cii)) / Decimal(str(acq_cii))
        return indexed_cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def generate_summary_statement(self, report: CapitalGainsReport) -> str:
        """Generate human-readable summary statement."""
        lines = [
            "=" * 60,
            f"CAPITAL GAINS STATEMENT - FY {report.financial_year}",
            f"Assessment Year: {report.assessment_year}",
            "=" * 60,
            "",
        ]

        if report.pan:
            lines.append(f"PAN: {report.pan}")
        if report.name:
            lines.append(f"Name: {report.name}")
        lines.append("")

        # STCG Section
        lines.extend(
            [
                "PART A: SHORT-TERM CAPITAL GAINS",
                "-" * 40,
                "A1. STCG on Equity (Section 111A) @ 15%:",
                f"    Taxable Gain: Rs {report.stcg_111a_total:,.2f}",
                "A2. STCG on Other Assets (Slab Rate):",
                f"    Taxable Gain: Rs {report.stcg_other_total:,.2f}",
                f"    TOTAL STCG: Rs {report.total_stcg:,.2f}",
                "",
            ]
        )

        # LTCG Section
        lines.extend(
            [
                "PART B: LONG-TERM CAPITAL GAINS",
                "-" * 40,
                "B4. LTCG on Equity (Section 112A) @ 10%:",
                f"    Gross Gain: Rs {report.ltcg_112a_total:,.2f}",
                f"    Exemption (u/s 112A): Rs {report.ltcg_112a_exemption:,.2f}",
                f"    Taxable Gain: Rs {max(report.ltcg_112a_total - report.ltcg_112a_exemption, Decimal('0')):,.2f}",
                "B1-B3. Other LTCG:",
                f"    Taxable Gain: Rs {report.ltcg_other_total:,.2f}",
                f"    TOTAL LTCG: Rs {report.total_ltcg:,.2f}",
                "",
            ]
        )

        # Summary
        lines.extend(
            [
                "SUMMARY",
                "-" * 40,
                f"Total Gains (before losses): Rs {report.total_gains:,.2f}",
                f"Total Losses: Rs {report.total_losses:,.2f}",
                f"Net Capital Gains: Rs {report.net_capital_gains:,.2f}",
                "",
            ]
        )

        # Tax calculation, priced per entry at the rate in force on its sale
        # date. FY 2024-25 straddles the 2024-07-23 change, so a single
        # financial year can contain gains taxed under two regimes.
        tax = self.estimate_tax(report)

        rate_note = (
            f"STCG rates applied: {tax['stcg_rates_applied']}"
            if tax["stcg_rates_applied"]
            else "STCG rates applied: n/a"
        )
        ltcg_rate_note = (
            f"LTCG rates applied: {tax['ltcg_rates_applied']}"
            if tax["ltcg_rates_applied"]
            else "LTCG rates applied: n/a"
        )

        lines.extend(
            [
                "ESTIMATED TAX LIABILITY",
                "-" * 40,
                f"STCG Tax: Rs {tax['stcg_tax']:,.2f}",
                f"  ({rate_note})",
                f"LTCG Tax: Rs {tax['ltcg_tax']:,.2f}",
                f"  ({ltcg_rate_note})",
                f"Subtotal: Rs {tax['tax_before_cess']:,.2f}",
                f"Health & Education Cess: Rs {tax['cess']:,.2f}",
                f"TOTAL TAX: Rs {tax['total_tax']:,.2f}",
                "",
                "=" * 60,
                "Note: This is an estimate. Actual tax may vary based on",
                "other income, deductions, and applicable surcharge.",
                "=" * 60,
            ]
        )

        return "\n".join(lines)

    def estimate_tax(self, report: CapitalGainsReport) -> dict:
        """
        Estimate tax liability, pricing each entry under its own regime.

        A financial year can span a rate change (FY 2024-25 contains both the
        pre- and post-2024-07-23 regimes), so entries are taxed individually by
        sale date rather than by applying one rate to a yearly total.

        Args:
            report: Capital gains report

        Returns:
            Dict with stcg_tax, ltcg_tax, cess, total_tax and the distinct
            rates that were applied.
        """
        stcg_tax = Decimal("0")
        ltcg_tax = Decimal("0")
        stcg_rates: set[Decimal] = set()
        ltcg_rates: set[Decimal] = set()
        cess_rates: set[Decimal] = set()

        for entry in report.entries:
            if entry.taxable_gain <= 0:
                continue

            regime = rules.resolve_regime(entry.sale_date)
            cess_rates.add(regime.cess_rate)

            if entry.section == ScheduleCGSection.STCG_111A:
                stcg_rates.add(regime.stcg_equity_rate)
                stcg_tax += entry.taxable_gain * regime.stcg_equity_rate
            elif entry.section == ScheduleCGSection.LTCG_112A:
                ltcg_rates.add(regime.ltcg_equity_rate)
                ltcg_tax += entry.taxable_gain * regime.ltcg_equity_rate
            elif entry.section in {
                ScheduleCGSection.LTCG_BONDS,
                ScheduleCGSection.LTCG_LISTED_OTHER,
                ScheduleCGSection.LTCG_LAND_BUILDING,
            }:
                ltcg_rates.add(regime.ltcg_other_rate)
                ltcg_tax += entry.taxable_gain * regime.ltcg_other_rate

        stcg_tax = stcg_tax.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        ltcg_tax = ltcg_tax.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        tax_before_cess = stcg_tax + ltcg_tax

        # Where a year spans a cess change, apply the highest rate present.
        cess_rate = max(cess_rates) if cess_rates else Decimal("0.04")
        cess = (tax_before_cess * cess_rate).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        def _fmt(rates: set[Decimal]) -> str:
            return ", ".join(f"{(r * 100).normalize():f}%" for r in sorted(rates))

        return {
            "stcg_tax": stcg_tax,
            "ltcg_tax": ltcg_tax,
            "tax_before_cess": tax_before_cess,
            "cess": cess,
            "cess_rate": cess_rate,
            "total_tax": tax_before_cess + cess,
            "stcg_rates_applied": _fmt(stcg_rates),
            "ltcg_rates_applied": _fmt(ltcg_rates),
        }

    def generate_scrip_wise_report(self, report: CapitalGainsReport) -> list[dict]:
        """
        Generate scrip-wise capital gains report.

        Groups entries by security symbol for easier verification.

        Args:
            report: Capital gains report

        Returns:
            List of scrip-wise summaries
        """
        scrip_data = {}

        for entry in report.entries:
            symbol = entry.symbol
            if symbol not in scrip_data:
                scrip_data[symbol] = {
                    "symbol": symbol,
                    "security_type": entry.security_type,
                    "total_quantity_sold": Decimal("0"),
                    "total_cost": Decimal("0"),
                    "total_proceeds": Decimal("0"),
                    "total_gain_loss": Decimal("0"),
                    "stcg": Decimal("0"),
                    "ltcg": Decimal("0"),
                    "transactions": [],
                }

            data = scrip_data[symbol]
            data["total_quantity_sold"] += entry.quantity
            data["total_cost"] += entry.cost_of_acquisition
            data["total_proceeds"] += entry.sale_consideration
            data["total_gain_loss"] += entry.capital_gain

            if entry.section in {ScheduleCGSection.STCG_111A, ScheduleCGSection.STCG_OTHER}:
                data["stcg"] += entry.capital_gain
            else:
                data["ltcg"] += entry.capital_gain

            data["transactions"].append(
                {
                    "date": entry.sale_date.isoformat(),
                    "quantity": str(entry.quantity),
                    "cost": str(entry.cost_of_acquisition),
                    "proceeds": str(entry.sale_consideration),
                    "gain_loss": str(entry.capital_gain),
                    "type": (
                        "STCG"
                        if entry.section
                        in {ScheduleCGSection.STCG_111A, ScheduleCGSection.STCG_OTHER}
                        else "LTCG"
                    ),
                }
            )

        # Convert to list and stringify decimals
        result = []
        for symbol, data in sorted(scrip_data.items()):
            result.append(
                {
                    "symbol": symbol,
                    "security_type": data["security_type"],
                    "total_quantity_sold": str(data["total_quantity_sold"]),
                    "total_cost": str(data["total_cost"]),
                    "total_proceeds": str(data["total_proceeds"]),
                    "total_gain_loss": str(data["total_gain_loss"]),
                    "stcg": str(data["stcg"]),
                    "ltcg": str(data["ltcg"]),
                    "num_transactions": len(data["transactions"]),
                    "transactions": data["transactions"],
                }
            )

        return result

    def export_for_itr(self, report: CapitalGainsReport) -> dict:
        """
        Export report in ITR-compatible format.

        Returns structured data matching ITR Schedule CG fields.

        Args:
            report: Capital gains report

        Returns:
            Dict with ITR field mappings
        """
        # ITR Schedule CG field mappings
        itr_data = {
            "scheduleCG": {
                # Short-term capital gains
                "shortTermCapGain": {
                    # A1: STCG on sale of equity shares (STT paid)
                    "equitySharesSTT": {
                        "saleConsideration": str(
                            sum(
                                e.sale_consideration
                                for e in report.entries
                                if e.section == ScheduleCGSection.STCG_111A
                            )
                        ),
                        "costOfAcquisition": str(
                            sum(
                                e.cost_of_acquisition
                                for e in report.entries
                                if e.section == ScheduleCGSection.STCG_111A
                            )
                        ),
                        "capitalGain": str(report.stcg_111a_total),
                    },
                    # A2: Other STCG
                    "otherAssets": {
                        "capitalGain": str(report.stcg_other_total),
                    },
                    "totalSTCG": str(report.total_stcg),
                },
                # Long-term capital gains
                "longTermCapGain": {
                    # B4: LTCG on equity (Section 112A)
                    "equitySharesSTT_112A": {
                        "saleConsideration": str(
                            sum(
                                e.sale_consideration
                                for e in report.entries
                                if e.section == ScheduleCGSection.LTCG_112A
                            )
                        ),
                        "costOfAcquisition": str(
                            sum(
                                e.cost_of_acquisition
                                for e in report.entries
                                if e.section == ScheduleCGSection.LTCG_112A
                            )
                        ),
                        "capitalGain": str(report.ltcg_112a_total),
                        "deductionUS112A": str(report.ltcg_112a_exemption),
                        "taxableCapGain": str(
                            max(report.ltcg_112a_total - report.ltcg_112a_exemption, Decimal("0"))
                        ),
                    },
                    "totalLTCG": str(report.total_ltcg),
                },
                "totalCapGains": str(report.net_capital_gains),
            },
            "metadata": {
                "financialYear": report.financial_year,
                "assessmentYear": report.assessment_year,
                "generatedDate": date.today().isoformat(),
                "transactionCount": len(report.entries),
            },
        }

        return itr_data
