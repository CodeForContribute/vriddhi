"""
Golden tests for the effective-dated capital gains rules engine.

Every assertion here is an exact rupee figure or an exact classification. Tests
that only assert ``> 0`` cannot catch a wrong tax rate -- which is how the
pre-Budget-2024 rates survived in this codebase undetected.

Reference rates:
  Transfers up to 2024-07-22 -- STCG 15%, LTCG 10% above Rs 1,00,000
  Transfers from 2024-07-23  -- STCG 20%, LTCG 12.5% above Rs 1,25,000
  Cess 4% on tax throughout.
"""

from datetime import date
from decimal import Decimal

import pytest

from vriddhi.tax import rules
from vriddhi.tax.classification import TaxClassifier
from vriddhi.tax.types import SecurityTaxCategory, TaxType

EQUITY = SecurityTaxCategory.LISTED_EQUITY


# ---------------------------------------------------------------------------
# Regime resolution
# ---------------------------------------------------------------------------


class TestRegimeResolution:
    """The regime must be selected by date of transfer."""

    @pytest.mark.parametrize(
        "transfer_date,name,stcg,ltcg,exemption",
        [
            (date(2020, 1, 1), "pre-FA2024", "0.15", "0.10", "100000"),
            (date(2024, 7, 22), "pre-FA2024", "0.15", "0.10", "100000"),
            (date(2024, 7, 23), "FA2024", "0.20", "0.125", "125000"),
            (date(2026, 3, 31), "FA2024", "0.20", "0.125", "125000"),
            (date(2026, 4, 1), "ITA2025", "0.20", "0.125", "125000"),
        ],
    )
    def test_regime_boundaries(self, transfer_date, name, stcg, ltcg, exemption):
        regime = rules.resolve_regime(transfer_date)
        assert regime.name == name
        assert regime.stcg_equity_rate == Decimal(stcg)
        assert regime.ltcg_equity_rate == Decimal(ltcg)
        assert regime.ltcg_equity_exemption == Decimal(exemption)

    def test_sections_renumbered_by_ita_2025(self):
        """Income-tax Act 2025 renumbers 111A -> 196 and 112A -> 198."""
        old = rules.resolve_regime(date(2026, 3, 31))
        new = rules.resolve_regime(date(2026, 4, 1))
        assert (old.stcg_section, old.ltcg_section) == ("111A", "112A")
        assert (new.stcg_section, new.ltcg_section) == ("196", "198")

    def test_indexation_withdrawn_by_fa2024(self):
        assert rules.resolve_regime(date(2024, 7, 22)).indexation_available is True
        assert rules.resolve_regime(date(2024, 7, 23)).indexation_available is False

    def test_36_month_bucket_abolished(self):
        """Gold and debt drop from 36 to 24 months; REIT/InVIT from 36 to 12."""
        old = rules.resolve_regime(date(2024, 7, 22))
        new = rules.resolve_regime(date(2024, 7, 23))
        assert old.gold_holding_months == 36
        assert new.gold_holding_months == 24
        assert old.business_trust_holding_months == 36
        assert new.business_trust_holding_months == 12


# ---------------------------------------------------------------------------
# Holding period -- the //30 regression
# ---------------------------------------------------------------------------


class TestHoldingPeriod:
    """Regression tests for the ``holding_days // 30`` misclassification."""

    def test_361_days_is_short_term(self):
        """
        The exact bug: 361 days // 30 == 12, which read as 12 months and
        classified this lot long-term. It is one day short of 12 calendar
        months and is short-term.
        """
        purchase, sale = date(2024, 1, 15), date(2025, 1, 10)
        assert (sale - purchase).days == 361
        assert (sale - purchase).days // 30 == 12  # what the old code saw
        assert rules.is_long_term(EQUITY, purchase, sale) is False

    def test_exactly_12_months_is_long_term(self):
        assert rules.is_long_term(EQUITY, date(2024, 1, 15), date(2025, 1, 15)) is True

    def test_one_day_before_12_months_is_short_term(self):
        assert rules.is_long_term(EQUITY, date(2024, 1, 15), date(2025, 1, 14)) is False

    @pytest.mark.parametrize("day", range(10, 15))
    def test_whole_360_to_365_day_window_is_short_term(self, day):
        """
        Every lot in this window was previously misclassified as long-term.

        2024 is a leap year, so 2024-01-15 to 2025-01-14 spans 365 days while
        still being one day short of 12 calendar months -- which is exactly why
        a day-count test cannot substitute for calendar arithmetic.
        """
        purchase = date(2024, 1, 15)
        sale = date(2025, 1, day)
        assert 361 <= (sale - purchase).days <= 365
        assert (sale - purchase).days // 30 >= 12  # the old code said long-term
        assert rules.is_long_term(EQUITY, purchase, sale) is False

    def test_leap_day_purchase(self):
        """29 Feb 2024 + 12 months == 28 Feb 2025."""
        purchase = date(2024, 2, 29)
        assert rules.is_long_term(EQUITY, purchase, date(2025, 2, 27)) is False
        assert rules.is_long_term(EQUITY, purchase, date(2025, 2, 28)) is True

    def test_leap_year_365_days_is_not_12_months(self):
        """
        Regression for the ``days >= 365`` test in the rebalancer: a lot bought
        2023-03-01 and sold 2024-02-29 is 365 days but only 11 calendar months.
        """
        purchase, sale = date(2023, 3, 1), date(2024, 2, 29)
        assert (sale - purchase).days == 365
        assert rules.is_long_term(EQUITY, purchase, sale) is False

    def test_holding_period_months_is_calendar_based(self):
        assert rules.holding_period_months(date(2024, 1, 15), date(2025, 1, 14)) == 11
        assert rules.holding_period_months(date(2024, 1, 15), date(2025, 1, 15)) == 12
        assert rules.holding_period_months(date(2024, 1, 15), date(2026, 7, 15)) == 30

    def test_days_until_long_term(self):
        assert rules.days_until_long_term(EQUITY, date(2024, 1, 15), date(2025, 1, 10)) == 5
        assert rules.days_until_long_term(EQUITY, date(2024, 1, 15), date(2025, 1, 15)) is None


# ---------------------------------------------------------------------------
# Tax computation -- exact rupee figures
# ---------------------------------------------------------------------------


class TestTaxComputation:
    """Exact liabilities. A wrong rate changes these numbers."""

    def test_ltcg_across_the_boundary(self):
        """
        Rs 5,00,000 LTCG on a 2-year holding.

        Pre-FA2024:  (500000 - 100000) * 10%   = 40,000 + 4% cess = 41,600
        FA2024:      (500000 - 125000) * 12.5% = 46,875 + 4% cess = 48,750
        """
        for sale, expected in [
            (date(2024, 7, 22), Decimal("41600.00")),
            (date(2024, 7, 23), Decimal("48750.00")),
        ]:
            calc = TaxClassifier().estimate_tax_on_sale(
                EQUITY,
                purchase_date=date(sale.year - 2, sale.month, sale.day),
                sale_date=sale,
                cost_basis=Decimal("1000000"),
                sale_proceeds=Decimal("1500000"),
            )
            assert calc.tax_type == TaxType.LTCG_EQUITY
            assert calc.total_tax == expected, f"{sale}: got {calc.total_tax}"

    def test_stcg_across_the_boundary(self):
        """
        Rs 1,00,000 STCG on a 3-month holding. No exemption applies.

        Pre-FA2024: 100000 * 15% = 15,000 + 4% cess = 15,600
        FA2024:     100000 * 20% = 20,000 + 4% cess = 20,800
        """
        for sale, expected in [
            (date(2024, 7, 22), Decimal("15600.00")),
            (date(2024, 7, 23), Decimal("20800.00")),
        ]:
            calc = TaxClassifier().estimate_tax_on_sale(
                EQUITY,
                purchase_date=date(sale.year, sale.month - 3, sale.day),
                sale_date=sale,
                cost_basis=Decimal("500000"),
                sale_proceeds=Decimal("600000"),
            )
            assert calc.tax_type == TaxType.STCG_EQUITY
            assert calc.total_tax == expected, f"{sale}: got {calc.total_tax}"

    def test_gain_fully_inside_exemption_is_untaxed(self):
        calc = TaxClassifier().estimate_tax_on_sale(
            EQUITY,
            purchase_date=date(2023, 1, 1),
            sale_date=date(2025, 1, 1),
            cost_basis=Decimal("100000"),
            sale_proceeds=Decimal("200000"),  # Rs 1,00,000 gain, under Rs 1.25L
        )
        assert calc.taxable_gain == Decimal("0")
        assert calc.total_tax == Decimal("0")

    def test_exemption_consumed_across_multiple_sales(self):
        """
        The Rs 1.25L exemption is annual, not per-transaction. Three sales of
        Rs 60,000 gain each consume 60k + 60k + 5k of exemption, leaving
        Rs 1,15,000 taxable in total on the third.
        """
        tc = TaxClassifier()
        gains = []
        for _ in range(3):
            calc = tc.estimate_tax_on_sale(
                EQUITY,
                purchase_date=date(2023, 1, 1),
                sale_date=date(2025, 6, 1),
                cost_basis=Decimal("100000"),
                sale_proceeds=Decimal("160000"),
                # track_exemption is False for estimates; use compute_tax below
            )
            gains.append(calc)

        # estimate_tax_on_sale does not consume the annual allowance
        assert all(g.exemption_used == Decimal("60000") for g in gains)

        # compute_tax with tracking does
        tc2 = TaxClassifier()
        used = []
        for _ in range(3):
            calc = tc2.compute_tax(
                gain=Decimal("60000"),
                tax_type=TaxType.LTCG_EQUITY,
                security_category=EQUITY,
                holding_days=800,
                sale_date=date(2025, 6, 1),
                track_exemption=True,
            )
            used.append(calc.exemption_used)
        assert used == [Decimal("60000"), Decimal("60000"), Decimal("5000")]
        assert tc2.ltcg_exemption_used_ytd == Decimal("125000")

    def test_capital_loss_attracts_no_tax(self):
        calc = TaxClassifier().estimate_tax_on_sale(
            EQUITY,
            purchase_date=date(2023, 1, 1),
            sale_date=date(2025, 1, 1),
            cost_basis=Decimal("200000"),
            sale_proceeds=Decimal("150000"),
        )
        assert calc.gross_gain == Decimal("-50000")
        assert calc.total_tax == Decimal("0")

    def test_surcharge_is_capped_for_special_rate_gains(self):
        """Surcharge on 111A/112A gains is capped at 15% even at higher slabs."""
        assert rules.cap_surcharge(Decimal("0.37"), date(2025, 1, 1)) == Decimal("0.15")
        assert rules.cap_surcharge(Decimal("0.10"), date(2025, 1, 1)) == Decimal("0.10")

    def test_cess_is_levied_on_tax_plus_surcharge(self):
        """
        Rs 10,00,000 STCG at 20% = 2,00,000 tax; 15% surcharge = 30,000;
        4% cess on 2,30,000 = 9,200. Total = 2,39,200.
        """
        calc = TaxClassifier().compute_tax(
            gain=Decimal("1000000"),
            tax_type=TaxType.STCG_EQUITY,
            security_category=EQUITY,
            holding_days=90,
            sale_date=date(2025, 1, 1),
            surcharge_rate=Decimal("0.15"),
        )
        assert calc.tax_amount == Decimal("200000.00")
        assert calc.surcharge == Decimal("30000.00")
        assert calc.cess == Decimal("9200.00")
        assert calc.total_tax == Decimal("239200.00")


# ---------------------------------------------------------------------------
# Specified mutual funds (s.50AA)
# ---------------------------------------------------------------------------


class TestSpecifiedMutualFunds:
    def test_debt_mf_after_apr_2023_is_always_short_term(self):
        """Held four years, still slab-rate: s.50AA overrides holding period."""
        tax_type = TaxClassifier().classify_gain(
            SecurityTaxCategory.DEBT_MF,
            purchase_date=date(2023, 4, 1),
            sale_date=date(2027, 4, 1),
        )
        assert tax_type == TaxType.STCG_DEBT

    def test_debt_mf_before_apr_2023_can_be_long_term(self):
        tax_type = TaxClassifier().classify_gain(
            SecurityTaxCategory.DEBT_MF,
            purchase_date=date(2023, 3, 31),
            sale_date=date(2027, 4, 1),
        )
        assert tax_type == TaxType.LTCG_DEBT

    def test_boundary_is_1_april_2023(self):
        assert rules.is_slab_only_debt(SecurityTaxCategory.DEBT_MF, date(2023, 3, 31)) is False
        assert rules.is_slab_only_debt(SecurityTaxCategory.DEBT_MF, date(2023, 4, 1)) is True

    def test_equity_is_unaffected_by_50aa(self):
        assert rules.is_slab_only_debt(EQUITY, date(2024, 1, 1)) is False


# ---------------------------------------------------------------------------
# Holding periods by asset class
# ---------------------------------------------------------------------------


class TestCorporateActionBasis:
    """
    Corporate actions must preserve aggregate cost basis and the holding clock.

    These lock in behaviour that is already correct, so a future refactor
    cannot silently break the cost-basis chain the tax engine depends on.
    """

    @staticmethod
    def _tracker():
        from uuid import uuid4

        from vriddhi.tax.lot_tracker import TaxLotTracker

        security_id = uuid4()
        tracker = TaxLotTracker(portfolio_id=uuid4())
        tracker.create_lot_from_purchase(
            security_id=security_id,
            symbol="RELIANCE",
            purchase_date=date(2023, 1, 15),
            quantity=Decimal("100"),
            price=Decimal("2000.00"),
        )
        return tracker, security_id

    def test_split_preserves_total_cost_basis_and_purchase_date(self):
        tracker, security_id = self._tracker()
        lot = tracker.get_lots_for_security(security_id)[0]
        basis_before = lot.cost_basis

        tracker.process_split(
            security_id=security_id,
            ex_date=date(2024, 6, 1),
            split_ratio_new=5,
            split_ratio_old=1,
        )

        assert lot.cost_basis == basis_before == Decimal("200000.00")
        assert lot.remaining_quantity == Decimal("500")
        assert lot.cost_per_unit == Decimal("400")
        # The holding clock must not restart on a split.
        assert lot.purchase_date == date(2023, 1, 15)
        assert rules.is_long_term(EQUITY, lot.purchase_date, date(2024, 6, 2)) is True

    def test_split_adjusts_grandfathering_fmv(self):
        """A 5:1 split must divide the 31-Jan-2018 FMV, or basis inflates 5x."""
        tracker, security_id = self._tracker()
        lot = tracker.get_lots_for_security(security_id)[0]
        lot.fmv_grandfathering = Decimal("2500.00")

        tracker.process_split(
            security_id=security_id,
            ex_date=date(2024, 6, 1),
            split_ratio_new=5,
            split_ratio_old=1,
        )
        assert lot.fmv_grandfathering == Decimal("500.00")

    def test_bonus_shares_have_nil_cost_and_their_own_holding_clock(self):
        """
        Bonus shares carry nil cost of acquisition and their holding period
        runs from the ex-date, not from the original purchase.
        """
        tracker, security_id = self._tracker()
        new_lots = tracker.process_bonus(
            security_id=security_id,
            symbol="RELIANCE",
            ex_date=date(2024, 6, 1),
            bonus_ratio_new=1,
            bonus_ratio_old=1,
        )

        assert len(new_lots) == 1
        bonus = new_lots[0]
        assert bonus.cost_basis == Decimal("0")
        assert bonus.original_quantity == Decimal("100")
        assert bonus.purchase_date == date(2024, 6, 1)
        # Sold five months after the ex-date the bonus lot is still short-term,
        # even though the originating lot is long-term.
        assert rules.is_long_term(EQUITY, bonus.purchase_date, date(2024, 11, 1)) is False


class TestScheduleCGAcrossRegimes:
    """
    The RIA deliverable: one financial year, two tax regimes, one filable report.

    FY 2024-25 straddles 2024-07-23, so a single Schedule CG must price some
    entries at the old rates and some at the new. Applying one rate to the
    yearly total -- which the report previously did -- is wrong for every
    portfolio that traded on both sides of that date.
    """

    @staticmethod
    def _event(sale_date, gain, ltcg, symbol):
        from uuid import uuid4

        from vriddhi.tax.lot_tracker import TaxEvent

        return TaxEvent(
            security_id=uuid4(),
            symbol=symbol,
            sale_date=sale_date,
            quantity_sold=Decimal("100"),
            sale_price=Decimal("2000"),
            sale_proceeds=Decimal("100000") + gain,
            acquisition_date=date(2022, 1, 1) if ltcg else date(2024, 5, 1),
            cost_basis_used=Decimal("100000"),
            gain_loss=gain,
            is_gain=gain > 0,
            tax_type="ltcg" if ltcg else "stcg",
            holding_period_days=900 if ltcg else 60,
        )

    def test_single_fy_report_prices_both_regimes(self):
        """
        Expected, computed by hand:
          STCG  100000 @ 15%  =  15,000   (sold 2024-07-22)
          STCG  100000 @ 20%  =  20,000   (sold 2024-07-23)
          LTCG (500000 - 125000 exemption) @ 10%   = 37,500 (2024-07-22)
          LTCG  500000 @ 12.5% (exemption spent)   = 62,500 (2024-07-23)
          Cess  4% of 135,000 = 5,400
          TOTAL = 140,400
        """
        from vriddhi.tax.reports import ScheduleCGGenerator

        gen = ScheduleCGGenerator(financial_year="2024-25")
        report = gen.generate_report(
            [
                self._event(date(2024, 7, 22), Decimal("500000"), True, "INFY"),
                self._event(date(2024, 7, 23), Decimal("500000"), True, "TCS"),
                self._event(date(2024, 7, 22), Decimal("100000"), False, "WIPRO"),
                self._event(date(2024, 7, 23), Decimal("100000"), False, "HCLTECH"),
            ],
            pan="ABCDE1234F",
            name="Test User",
        )
        tax = gen.estimate_tax(report)

        assert len(report.entries) == 4
        assert tax["stcg_rates_applied"] == "15%, 20%"
        assert tax["ltcg_rates_applied"] == "10%, 12.5%"
        assert tax["stcg_tax"] == Decimal("35000.00")
        assert tax["ltcg_tax"] == Decimal("100000.00")
        assert tax["cess"] == Decimal("5400.00")
        assert tax["total_tax"] == Decimal("140400.00")

    def test_report_is_filable_scrip_wise(self):
        """Schedule 112A is reported per scrip, so entries must name a symbol."""
        from vriddhi.tax.reports import ScheduleCGGenerator

        gen = ScheduleCGGenerator(financial_year="2024-25")
        report = gen.generate_report(
            [self._event(date(2024, 7, 23), Decimal("500000"), True, "TCS")]
        )
        assert report.entries[0].symbol == "TCS"
        assert report.entries[0].acquisition_date == date(2022, 1, 1)
        assert len(gen.generate_scrip_wise_report(report)) == 1
        assert "scheduleCG" in gen.export_for_itr(report)

    def test_acquisition_date_derived_when_absent(self):
        """Legacy events without an explicit acquisition date stay filable."""
        from vriddhi.tax.lot_tracker import TaxEvent

        event = TaxEvent(
            symbol="INFY",
            sale_date=date(2025, 1, 15),
            holding_period_days=400,
            tax_type="ltcg",
        )
        assert event.acquisition_date is None
        assert event.effective_acquisition_date == date(2023, 12, 12)
        assert (event.sale_date - event.effective_acquisition_date).days == 400
        assert event.is_ltcg is True


class TestAssetClassHoldingPeriods:
    def test_gold_etf_36_months_before_fa2024(self):
        """Gold held 30 months: long-term after FA2024, short-term before."""
        purchase = date(2022, 1, 1)
        assert rules.is_long_term(SecurityTaxCategory.GOLD_ETF, purchase, date(2024, 7, 1)) is False
        assert rules.is_long_term(SecurityTaxCategory.GOLD_ETF, purchase, date(2024, 7, 23)) is True

    def test_reit_drops_from_36_to_12_months(self):
        purchase = date(2023, 1, 1)
        # 18 months: short-term under the old 36-month rule
        assert rules.is_long_term(SecurityTaxCategory.REIT, purchase, date(2024, 7, 1)) is False
        # same lot sold after the change qualifies under the 12-month rule
        assert rules.is_long_term(SecurityTaxCategory.REIT, purchase, date(2024, 7, 23)) is True

    def test_unlisted_equity_stays_24_months(self):
        purchase = date(2023, 1, 1)
        cat = SecurityTaxCategory.UNLISTED_EQUITY
        assert rules.is_long_term(cat, purchase, date(2024, 12, 31)) is False
        assert rules.is_long_term(cat, purchase, date(2025, 1, 1)) is True
