"""
Stress Testing Module for Indian Portfolios.

Provides historical and hypothetical stress testing:
- Historical scenarios (2008 GFC, COVID crash, etc.)
- Hypothetical shocks (INR depreciation, oil spike, etc.)
- Sensitivity analysis
- Scenario generation

Includes India-specific crisis scenarios with actual
market returns during those periods.
"""

from dataclasses import dataclass, field
from datetime import date
from enum import Enum

import numpy as np
import structlog

logger = structlog.get_logger(__name__)


class ScenarioType(Enum):
    """Types of stress scenarios."""

    HISTORICAL = "historical"
    HYPOTHETICAL = "hypothetical"
    SENSITIVITY = "sensitivity"
    MONTE_CARLO = "monte_carlo"


@dataclass
class HistoricalScenario:
    """Historical stress scenario with actual market returns."""

    # Required fields (no defaults) must come first
    name: str
    description: str
    start_date: date
    end_date: date

    # Market returns during the scenario (required)
    nifty_return: float  # Nifty 50 total return
    nifty_bank_return: float  # Bank Nifty return
    midcap_return: float  # Nifty Midcap 100
    smallcap_return: float  # Nifty Smallcap 100

    # Fields with defaults
    scenario_type: ScenarioType = ScenarioType.HISTORICAL

    # Sector returns
    sector_returns: dict[str, float] = field(default_factory=dict)

    # Other indicators
    inr_usd_change: float = 0.0  # INR depreciation (positive = weaker INR)
    india_vix_peak: float = 0.0
    fii_outflow: float = 0.0  # FII net outflow in crores
    gold_return: float = 0.0
    crude_change: float = 0.0

    # Duration and severity
    peak_to_trough_days: int = 0
    recovery_days: int = 0

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "name": self.name,
            "description": self.description,
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "scenario_type": self.scenario_type.value,
            "nifty_return": self.nifty_return,
            "nifty_bank_return": self.nifty_bank_return,
            "midcap_return": self.midcap_return,
            "smallcap_return": self.smallcap_return,
            "sector_returns": self.sector_returns,
            "inr_usd_change": self.inr_usd_change,
            "india_vix_peak": self.india_vix_peak,
            "fii_outflow": self.fii_outflow,
            "gold_return": self.gold_return,
            "crude_change": self.crude_change,
            "peak_to_trough_days": self.peak_to_trough_days,
            "recovery_days": self.recovery_days,
        }


# Pre-defined Indian market crisis scenarios
INDIAN_CRISIS_SCENARIOS = {
    "gfc_2008": HistoricalScenario(
        name="Global Financial Crisis 2008",
        description="Lehman collapse and global credit crisis impact on Indian markets",
        start_date=date(2008, 1, 8),
        end_date=date(2009, 3, 9),
        nifty_return=-0.55,  # 55% drawdown
        nifty_bank_return=-0.65,
        midcap_return=-0.70,
        smallcap_return=-0.75,
        sector_returns={
            "IT": -0.45,
            "Banking": -0.65,
            "Realty": -0.85,
            "Metals": -0.70,
            "Auto": -0.55,
            "Pharma": -0.30,
            "FMCG": -0.25,
            "Energy": -0.50,
        },
        inr_usd_change=0.25,  # INR weakened 25%
        india_vix_peak=85.0,
        fii_outflow=52000,  # Rs 52,000 crores
        gold_return=0.25,
        crude_change=-0.70,  # Oil crashed 70%
        peak_to_trough_days=280,
        recovery_days=520,
    ),
    "taper_tantrum_2013": HistoricalScenario(
        name="Taper Tantrum 2013",
        description="Fed taper announcement causing EM outflows and INR crash",
        start_date=date(2013, 5, 22),
        end_date=date(2013, 8, 28),
        nifty_return=-0.15,
        nifty_bank_return=-0.25,
        midcap_return=-0.20,
        smallcap_return=-0.25,
        sector_returns={
            "IT": 0.05,  # IT benefited from weak INR
            "Banking": -0.30,
            "Realty": -0.35,
            "Metals": -0.25,
            "Auto": -0.20,
            "Pharma": 0.00,
            "FMCG": -0.10,
        },
        inr_usd_change=0.20,  # INR crashed 20%
        india_vix_peak=32.0,
        fii_outflow=12000,
        gold_return=-0.05,
        crude_change=0.10,
        peak_to_trough_days=98,
        recovery_days=180,
    ),
    "demonetization_2016": HistoricalScenario(
        name="Demonetization 2016",
        description="Nov 8 demonetization announcement shock",
        start_date=date(2016, 11, 8),
        end_date=date(2016, 12, 26),
        nifty_return=-0.08,
        nifty_bank_return=-0.12,
        midcap_return=-0.10,
        smallcap_return=-0.15,
        sector_returns={
            "Banking": -0.12,
            "Realty": -0.20,
            "Auto": -0.15,
            "FMCG": -0.05,
            "IT": -0.05,
            "Pharma": -0.08,
        },
        inr_usd_change=0.02,
        india_vix_peak=22.0,
        fii_outflow=8000,
        gold_return=0.02,
        crude_change=0.05,
        peak_to_trough_days=48,
        recovery_days=90,
    ),
    "ilfs_crisis_2018": HistoricalScenario(
        name="IL&FS Crisis 2018",
        description="IL&FS default triggering NBFC liquidity crisis",
        start_date=date(2018, 9, 1),
        end_date=date(2018, 10, 26),
        nifty_return=-0.12,
        nifty_bank_return=-0.18,
        midcap_return=-0.20,
        smallcap_return=-0.25,
        sector_returns={
            "Banking": -0.20,
            "NBFC": -0.40,
            "Realty": -0.30,
            "Auto": -0.15,
            "IT": -0.08,
            "Pharma": -0.10,
        },
        inr_usd_change=0.08,
        india_vix_peak=24.0,
        fii_outflow=15000,
        gold_return=0.05,
        crude_change=0.15,
        peak_to_trough_days=55,
        recovery_days=150,
    ),
    "covid_crash_2020": HistoricalScenario(
        name="COVID-19 Crash 2020",
        description="March 2020 pandemic-induced market crash",
        start_date=date(2020, 2, 19),
        end_date=date(2020, 3, 23),
        nifty_return=-0.38,
        nifty_bank_return=-0.45,
        midcap_return=-0.40,
        smallcap_return=-0.45,
        sector_returns={
            "Banking": -0.45,
            "Auto": -0.40,
            "Realty": -0.50,
            "Metals": -0.35,
            "IT": -0.30,
            "Pharma": -0.20,
            "FMCG": -0.25,
            "Energy": -0.40,
        },
        inr_usd_change=0.06,
        india_vix_peak=83.0,
        fii_outflow=65000,  # Massive FII outflow
        gold_return=0.05,
        crude_change=-0.65,
        peak_to_trough_days=23,  # Very fast crash
        recovery_days=180,  # V-shaped recovery
    ),
    "rate_hike_2022": HistoricalScenario(
        name="Fed Rate Hike Cycle 2022",
        description="Aggressive Fed rate hikes causing global risk-off",
        start_date=date(2022, 1, 1),
        end_date=date(2022, 6, 17),
        nifty_return=-0.15,
        nifty_bank_return=-0.12,
        midcap_return=-0.20,
        smallcap_return=-0.25,
        sector_returns={
            "IT": -0.30,  # IT hit hard
            "Banking": -0.12,
            "Realty": -0.20,
            "Metals": -0.15,
            "Auto": -0.18,
            "Pharma": -0.10,
            "FMCG": -0.08,
        },
        inr_usd_change=0.05,
        india_vix_peak=28.0,
        fii_outflow=45000,
        gold_return=0.00,
        crude_change=0.50,  # Oil spiked
        peak_to_trough_days=167,
        recovery_days=120,
    ),
}


@dataclass
class StressTestResult:
    """Result of stress testing a portfolio."""

    scenario_name: str
    scenario_type: ScenarioType
    portfolio_return: float
    benchmark_return: float
    relative_return: float
    max_drawdown: float
    component_contributions: dict[str, float]
    sector_impacts: dict[str, float]
    recovery_estimate_days: int | None
    risk_metrics: dict[str, float]
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "scenario_name": self.scenario_name,
            "scenario_type": self.scenario_type.value,
            "portfolio_return": self.portfolio_return,
            "benchmark_return": self.benchmark_return,
            "relative_return": self.relative_return,
            "max_drawdown": self.max_drawdown,
            "component_contributions": self.component_contributions,
            "sector_impacts": self.sector_impacts,
            "recovery_estimate_days": self.recovery_estimate_days,
            "risk_metrics": self.risk_metrics,
            "warnings": self.warnings,
        }


class StressTester:
    """
    Portfolio stress testing engine.

    Applies historical and hypothetical scenarios to portfolios
    to assess potential losses and recovery paths.
    """

    def __init__(self):
        """Initialize stress tester with pre-loaded scenarios."""
        self.historical_scenarios = INDIAN_CRISIS_SCENARIOS.copy()
        self.logger = logger.bind(component="StressTester")

    def run_historical_stress_test(
        self,
        portfolio_weights: np.ndarray,
        security_sectors: dict[str, str],
        security_market_caps: dict[str, str],
        scenario_name: str,
    ) -> StressTestResult:
        """
        Run stress test using historical scenario.

        Args:
            portfolio_weights: Portfolio weights
            security_sectors: Mapping of security_id to sector
            security_market_caps: Mapping to "large", "mid", "small"
            scenario_name: Name of scenario to apply

        Returns:
            StressTestResult with impact analysis
        """
        if scenario_name not in self.historical_scenarios:
            raise ValueError(f"Unknown scenario: {scenario_name}")

        scenario = self.historical_scenarios[scenario_name]

        # Calculate portfolio impact
        portfolio_return = 0.0
        component_contributions = {}
        sector_impacts = {}
        warnings = []

        for _i, (sec_id, weight) in enumerate(
            zip(security_sectors.keys(), portfolio_weights, strict=False)
        ):
            sector = security_sectors.get(sec_id, "Other")
            market_cap = security_market_caps.get(sec_id, "large")

            # Get sector return from scenario
            if sector in scenario.sector_returns:
                sector_return = scenario.sector_returns[sector]
            else:
                # Use market cap index as proxy
                if market_cap == "small":
                    sector_return = scenario.smallcap_return
                elif market_cap == "mid":
                    sector_return = scenario.midcap_return
                else:
                    sector_return = scenario.nifty_return

            # Apply size adjustment
            if market_cap == "small":
                sector_return *= 1.2  # Small caps more volatile
            elif market_cap == "mid":
                sector_return *= 1.1

            contribution = weight * sector_return
            portfolio_return += contribution
            component_contributions[sec_id] = contribution

            if sector not in sector_impacts:
                sector_impacts[sector] = 0.0
            sector_impacts[sector] += contribution

        # Compare to benchmark
        benchmark_return = scenario.nifty_return
        relative_return = portfolio_return - benchmark_return

        # Check for concentration risks
        for sector, impact in sector_impacts.items():
            if abs(impact) > 0.15:  # More than 15% impact from one sector
                warnings.append(f"High concentration risk in {sector}: {impact*100:.1f}% impact")

        # Estimate recovery
        recovery_days = None
        if scenario.recovery_days > 0:
            # Scale recovery based on relative drawdown
            drawdown_ratio = abs(portfolio_return) / abs(scenario.nifty_return)
            recovery_days = int(scenario.recovery_days * drawdown_ratio)

        # Additional risk metrics
        risk_metrics = {
            "scenario_vix_peak": scenario.india_vix_peak,
            "scenario_fii_outflow_cr": scenario.fii_outflow,
            "scenario_duration_days": scenario.peak_to_trough_days,
            "inr_impact": scenario.inr_usd_change,
            "crude_impact": scenario.crude_change,
        }

        return StressTestResult(
            scenario_name=scenario.name,
            scenario_type=ScenarioType.HISTORICAL,
            portfolio_return=portfolio_return,
            benchmark_return=benchmark_return,
            relative_return=relative_return,
            max_drawdown=abs(portfolio_return),
            component_contributions=component_contributions,
            sector_impacts=sector_impacts,
            recovery_estimate_days=recovery_days,
            risk_metrics=risk_metrics,
            warnings=warnings,
        )

    def run_all_historical_scenarios(
        self,
        portfolio_weights: np.ndarray,
        security_sectors: dict[str, str],
        security_market_caps: dict[str, str],
    ) -> dict[str, StressTestResult]:
        """
        Run all historical stress scenarios.

        Args:
            portfolio_weights: Portfolio weights
            security_sectors: Security to sector mapping
            security_market_caps: Security to market cap mapping

        Returns:
            Dictionary of scenario name to result
        """
        results = {}
        for scenario_name in self.historical_scenarios:
            results[scenario_name] = self.run_historical_stress_test(
                portfolio_weights,
                security_sectors,
                security_market_caps,
                scenario_name,
            )
        return results

    def run_hypothetical_scenario(
        self,
        portfolio_weights: np.ndarray,
        security_betas: dict[str, float],
        security_sectors: dict[str, str],
        market_shock: float,
        sector_shocks: dict[str, float] | None = None,
        inr_shock: float = 0.0,
        crude_shock: float = 0.0,
        vix_level: float = 25.0,
    ) -> StressTestResult:
        """
        Run hypothetical stress scenario.

        Args:
            portfolio_weights: Portfolio weights
            security_betas: Market betas for each security
            security_sectors: Security to sector mapping
            market_shock: Overall market return shock
            sector_shocks: Additional sector-specific shocks
            inr_shock: INR depreciation shock
            crude_shock: Crude oil price shock
            vix_level: Assumed VIX level during stress

        Returns:
            StressTestResult
        """
        sector_shocks = sector_shocks or {}

        portfolio_return = 0.0
        component_contributions = {}
        sector_impacts = {}

        for _i, (sec_id, weight) in enumerate(
            zip(security_betas.keys(), portfolio_weights, strict=False)
        ):
            beta = security_betas.get(sec_id, 1.0)
            sector = security_sectors.get(sec_id, "Other")

            # Base impact from market
            security_return = beta * market_shock

            # Add sector-specific shock
            if sector in sector_shocks:
                security_return += sector_shocks[sector]

            # INR impact (IT/Pharma benefit, others hurt)
            if inr_shock != 0:
                if sector in ["IT", "Pharma"]:
                    security_return += inr_shock * 0.3  # Benefit
                else:
                    security_return -= inr_shock * 0.1  # Slight hurt

            # Crude impact
            if crude_shock != 0:
                if sector == "Energy":
                    security_return += crude_shock * 0.5
                elif sector in ["Aviation", "Paints"]:
                    security_return -= crude_shock * 0.3

            contribution = weight * security_return
            portfolio_return += contribution
            component_contributions[sec_id] = contribution

            if sector not in sector_impacts:
                sector_impacts[sector] = 0.0
            sector_impacts[sector] += contribution

        # Risk metrics for hypothetical
        risk_metrics = {
            "market_shock": market_shock,
            "inr_shock": inr_shock,
            "crude_shock": crude_shock,
            "assumed_vix": vix_level,
        }

        return StressTestResult(
            scenario_name="Hypothetical Scenario",
            scenario_type=ScenarioType.HYPOTHETICAL,
            portfolio_return=portfolio_return,
            benchmark_return=market_shock,
            relative_return=portfolio_return - market_shock,
            max_drawdown=abs(portfolio_return),
            component_contributions=component_contributions,
            sector_impacts=sector_impacts,
            recovery_estimate_days=None,
            risk_metrics=risk_metrics,
            warnings=[],
        )

    def sensitivity_analysis(
        self,
        portfolio_weights: np.ndarray,
        security_betas: dict[str, float],
        security_sectors: dict[str, str],
        shock_range: tuple[float, float] = (-0.30, 0.0),
        n_points: int = 10,
    ) -> dict:
        """
        Run sensitivity analysis across range of market shocks.

        Args:
            portfolio_weights: Portfolio weights
            security_betas: Market betas
            security_sectors: Sector mapping
            shock_range: Range of market shocks to test
            n_points: Number of points in range

        Returns:
            Sensitivity results
        """
        shocks = np.linspace(shock_range[0], shock_range[1], n_points)
        results = []

        for shock in shocks:
            result = self.run_hypothetical_scenario(
                portfolio_weights,
                security_betas,
                security_sectors,
                market_shock=shock,
            )
            results.append(
                {
                    "market_shock": shock,
                    "portfolio_return": result.portfolio_return,
                    "relative_return": result.relative_return,
                }
            )

        # Compute sensitivity metrics
        portfolio_returns = [r["portfolio_return"] for r in results]
        market_shocks = [r["market_shock"] for r in results]

        # Portfolio beta (slope of regression)
        if len(set(market_shocks)) > 1:
            portfolio_beta = np.polyfit(market_shocks, portfolio_returns, 1)[0]
        else:
            portfolio_beta = 1.0

        return {
            "shock_points": results,
            "portfolio_beta": portfolio_beta,
            "worst_case_return": min(portfolio_returns),
            "best_case_return": max(portfolio_returns),
            "range_tested": shock_range,
        }

    def get_scenario_summary(self) -> list[dict]:
        """Get summary of all available scenarios."""
        return [
            {
                "name": name,
                "description": scenario.description,
                "start_date": scenario.start_date.isoformat(),
                "end_date": scenario.end_date.isoformat(),
                "nifty_return": scenario.nifty_return,
                "duration_days": scenario.peak_to_trough_days,
                "vix_peak": scenario.india_vix_peak,
            }
            for name, scenario in self.historical_scenarios.items()
        ]

    def add_custom_scenario(
        self,
        name: str,
        scenario: HistoricalScenario,
    ) -> None:
        """Add a custom scenario to the library."""
        self.historical_scenarios[name] = scenario
        self.logger.info("custom_scenario_added", name=name)

    def worst_case_analysis(
        self,
        portfolio_weights: np.ndarray,
        security_sectors: dict[str, str],
        security_market_caps: dict[str, str],
    ) -> dict:
        """
        Find worst-case scenario for portfolio.

        Args:
            portfolio_weights: Portfolio weights
            security_sectors: Sector mapping
            security_market_caps: Market cap mapping

        Returns:
            Worst case analysis
        """
        all_results = self.run_all_historical_scenarios(
            portfolio_weights,
            security_sectors,
            security_market_caps,
        )

        # Find worst scenario
        worst_scenario = min(
            all_results.items(),
            key=lambda x: x[1].portfolio_return,
        )

        # Average across scenarios
        avg_return = np.mean([r.portfolio_return for r in all_results.values()])

        # Sector vulnerability
        sector_vulnerabilities = {}
        for result in all_results.values():
            for sector, impact in result.sector_impacts.items():
                if sector not in sector_vulnerabilities:
                    sector_vulnerabilities[sector] = []
                sector_vulnerabilities[sector].append(impact)

        avg_sector_impact = {
            sector: np.mean(impacts) for sector, impacts in sector_vulnerabilities.items()
        }

        return {
            "worst_scenario_name": worst_scenario[0],
            "worst_scenario_return": worst_scenario[1].portfolio_return,
            "worst_scenario_details": worst_scenario[1].to_dict(),
            "average_scenario_return": avg_return,
            "sector_vulnerability": avg_sector_impact,
            "most_vulnerable_sector": min(avg_sector_impact.items(), key=lambda x: x[1])[0],
            "all_scenario_returns": {
                name: result.portfolio_return for name, result in all_results.items()
            },
        }
