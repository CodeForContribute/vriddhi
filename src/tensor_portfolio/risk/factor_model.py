"""
Indian Multi-Factor Risk Model.

Implements an 11-factor model specific to Indian equity markets,
capturing systematic risk factors unique to India.

Factors:
1. Market (Nifty 50 excess return)
2. Size (Small Cap - Large Cap)
3. Value (Composite: P/B, P/E, EV/EBITDA)
4. Momentum (12M - 1M return)
5. Quality (ROE, D/E, earnings stability)
6. Low Volatility
7. FII Ownership (high FII stocks factor)
8. Promoter Holding (governance proxy)
9. PSU Factor (public sector premium/discount)
10. Liquidity (F&O vs cash-only)
11. Export Factor (IT/Pharma INR sensitivity)
"""

from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Optional

import numpy as np
from scipy import stats
import structlog

logger = structlog.get_logger(__name__)


class IndianFactor(Enum):
    """Indian market risk factors."""

    MARKET = "market"  # Market risk premium
    SIZE = "size"  # Small minus Big
    VALUE = "value"  # High B/M minus Low B/M
    MOMENTUM = "momentum"  # Winners minus Losers
    QUALITY = "quality"  # High quality minus Low quality
    LOW_VOL = "low_vol"  # Low volatility minus High volatility
    FII_OWNERSHIP = "fii_ownership"  # High FII minus Low FII
    PROMOTER = "promoter"  # High promoter minus Low promoter
    PSU = "psu"  # PSU minus Private
    LIQUIDITY = "liquidity"  # F&O minus Cash-only
    EXPORT = "export"  # Export-oriented minus Domestic


# Factor definitions and typical characteristics
INDIAN_FACTORS = {
    IndianFactor.MARKET: {
        "name": "Market",
        "description": "Nifty 50 excess return over risk-free rate",
        "typical_premium": 0.08,  # ~8% annual
        "typical_volatility": 0.18,
    },
    IndianFactor.SIZE: {
        "name": "Size (SMB)",
        "description": "Small Cap minus Large Cap returns",
        "typical_premium": 0.03,  # ~3% annual
        "typical_volatility": 0.12,
    },
    IndianFactor.VALUE: {
        "name": "Value (HML)",
        "description": "High Book-to-Market minus Low B/M",
        "typical_premium": 0.02,  # ~2% annual
        "typical_volatility": 0.10,
    },
    IndianFactor.MOMENTUM: {
        "name": "Momentum (WML)",
        "description": "Past 12M winners minus losers",
        "typical_premium": 0.06,  # ~6% annual
        "typical_volatility": 0.14,
    },
    IndianFactor.QUALITY: {
        "name": "Quality (QMJ)",
        "description": "High ROE, low leverage, stable earnings",
        "typical_premium": 0.03,  # ~3% annual
        "typical_volatility": 0.08,
    },
    IndianFactor.LOW_VOL: {
        "name": "Low Volatility",
        "description": "Low volatility minus high volatility stocks",
        "typical_premium": 0.02,  # ~2% annual
        "typical_volatility": 0.07,
    },
    IndianFactor.FII_OWNERSHIP: {
        "name": "FII Ownership",
        "description": "High FII holding minus low FII stocks",
        "typical_premium": 0.01,  # ~1% annual
        "typical_volatility": 0.09,
    },
    IndianFactor.PROMOTER: {
        "name": "Promoter Holding",
        "description": "High promoter stake (governance proxy)",
        "typical_premium": 0.015,  # ~1.5% annual
        "typical_volatility": 0.08,
    },
    IndianFactor.PSU: {
        "name": "PSU Factor",
        "description": "Public Sector vs Private sector",
        "typical_premium": -0.01,  # Usually negative
        "typical_volatility": 0.12,
    },
    IndianFactor.LIQUIDITY: {
        "name": "Liquidity",
        "description": "F&O stocks vs cash-only stocks",
        "typical_premium": 0.02,  # ~2% annual
        "typical_volatility": 0.06,
    },
    IndianFactor.EXPORT: {
        "name": "Export Factor",
        "description": "IT/Pharma export-oriented vs domestic",
        "typical_premium": 0.01,  # ~1% annual, INR sensitive
        "typical_volatility": 0.11,
    },
}


@dataclass
class FactorExposure:
    """Factor exposure (beta) for a security."""

    security_id: str
    symbol: str
    exposures: dict[IndianFactor, float]
    r_squared: float
    residual_volatility: float
    estimation_date: date
    lookback_days: int = 252

    def get_exposure(self, factor: IndianFactor) -> float:
        """Get exposure to a specific factor."""
        return self.exposures.get(factor, 0.0)

    @property
    def market_beta(self) -> float:
        """Get market beta."""
        return self.get_exposure(IndianFactor.MARKET)

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "security_id": self.security_id,
            "symbol": self.symbol,
            "exposures": {k.value: v for k, v in self.exposures.items()},
            "r_squared": self.r_squared,
            "residual_volatility": self.residual_volatility,
            "estimation_date": self.estimation_date.isoformat(),
            "lookback_days": self.lookback_days,
        }


@dataclass
class FactorReturn:
    """Daily factor returns."""

    date: date
    returns: dict[IndianFactor, float]

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "date": self.date.isoformat(),
            "returns": {k.value: v for k, v in self.returns.items()},
        }


@dataclass
class FactorRiskDecomposition:
    """Portfolio risk decomposition by factors."""

    total_variance: float
    factor_variance: float
    specific_variance: float
    factor_contributions: dict[IndianFactor, float]
    marginal_contributions: dict[IndianFactor, float]
    r_squared: float

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "total_variance": self.total_variance,
            "total_volatility": np.sqrt(self.total_variance),
            "factor_variance": self.factor_variance,
            "specific_variance": self.specific_variance,
            "factor_contributions": {k.value: v for k, v in self.factor_contributions.items()},
            "marginal_contributions": {k.value: v for k, v in self.marginal_contributions.items()},
            "r_squared": self.r_squared,
            "percent_factor_risk": self.factor_variance / self.total_variance * 100 if self.total_variance > 0 else 0,
        }


class IndianFactorModel:
    """
    Multi-factor risk model for Indian equities.

    Estimates factor exposures and decomposes portfolio risk
    into systematic (factor) and idiosyncratic components.
    """

    RISK_FREE_RATE = 0.065  # ~6.5% annual (RBI repo rate approximation)
    TRADING_DAYS = 252

    def __init__(
        self,
        factors: Optional[list[IndianFactor]] = None,
        lookback_days: int = 252,
    ):
        """
        Initialize factor model.

        Args:
            factors: List of factors to use (default: all 11)
            lookback_days: Lookback period for estimation
        """
        self.factors = factors or list(IndianFactor)
        self.lookback_days = lookback_days
        self.factor_returns: list[FactorReturn] = []
        self.factor_covariance: Optional[np.ndarray] = None
        self.exposures: dict[str, FactorExposure] = {}
        self.logger = logger.bind(component="IndianFactorModel")

    def estimate_exposures(
        self,
        security_id: str,
        symbol: str,
        security_returns: np.ndarray,
        factor_returns_matrix: np.ndarray,
        estimation_date: Optional[date] = None,
    ) -> FactorExposure:
        """
        Estimate factor exposures for a security.

        Uses OLS regression of security returns on factor returns.

        Args:
            security_id: Security identifier
            symbol: Security symbol
            security_returns: Array of security returns
            factor_returns_matrix: Matrix of factor returns (n_days, n_factors)
            estimation_date: Date of estimation

        Returns:
            FactorExposure with betas for each factor
        """
        estimation_date = estimation_date or date.today()

        # Ensure matching lengths
        min_len = min(len(security_returns), len(factor_returns_matrix))
        y = security_returns[-min_len:]
        X = factor_returns_matrix[-min_len:]

        # Add constant for intercept
        X_with_const = np.column_stack([np.ones(len(X)), X])

        # OLS regression
        try:
            betas, residuals, rank, s = np.linalg.lstsq(X_with_const, y, rcond=None)

            # Extract factor betas (skip intercept)
            factor_betas = betas[1:]

            # R-squared
            y_pred = X_with_const @ betas
            ss_res = np.sum((y - y_pred) ** 2)
            ss_tot = np.sum((y - np.mean(y)) ** 2)
            r_squared = 1 - ss_res / ss_tot if ss_tot > 0 else 0

            # Residual volatility
            resid = y - y_pred
            residual_vol = float(np.std(resid) * np.sqrt(self.TRADING_DAYS))

        except np.linalg.LinAlgError:
            # Fallback to simple estimation
            factor_betas = np.zeros(len(self.factors))
            factor_betas[0] = 1.0  # Market beta = 1
            r_squared = 0.0
            residual_vol = float(np.std(security_returns) * np.sqrt(self.TRADING_DAYS))

        # Create exposure dict
        exposures = {
            factor: float(factor_betas[i])
            for i, factor in enumerate(self.factors)
        }

        exposure = FactorExposure(
            security_id=security_id,
            symbol=symbol,
            exposures=exposures,
            r_squared=float(max(0, min(1, r_squared))),
            residual_volatility=residual_vol,
            estimation_date=estimation_date,
            lookback_days=min_len,
        )

        self.exposures[security_id] = exposure
        return exposure

    def compute_factor_returns(
        self,
        return_date: date,
        nifty_return: float,
        size_return: float,
        value_return: float,
        momentum_return: float,
        quality_return: float,
        low_vol_return: float,
        fii_return: float,
        promoter_return: float,
        psu_return: float,
        liquidity_return: float,
        export_return: float,
    ) -> FactorReturn:
        """
        Record daily factor returns.

        In production, these would be computed from long-short portfolios.

        Args:
            return_date: Date of returns
            nifty_return: Nifty 50 return (excess over risk-free)
            size_return: Small minus Big return
            value_return: Value minus Growth return
            momentum_return: Winners minus Losers return
            quality_return: Quality minus Junk return
            low_vol_return: Low vol minus High vol return
            fii_return: High FII minus Low FII return
            promoter_return: High promoter minus Low promoter return
            psu_return: PSU minus Private return
            liquidity_return: Liquid minus Illiquid return
            export_return: Export minus Domestic return

        Returns:
            FactorReturn for the day
        """
        # Adjust market return for risk-free rate
        rf_daily = self.RISK_FREE_RATE / self.TRADING_DAYS
        market_excess = nifty_return - rf_daily

        factor_return = FactorReturn(
            date=return_date,
            returns={
                IndianFactor.MARKET: market_excess,
                IndianFactor.SIZE: size_return,
                IndianFactor.VALUE: value_return,
                IndianFactor.MOMENTUM: momentum_return,
                IndianFactor.QUALITY: quality_return,
                IndianFactor.LOW_VOL: low_vol_return,
                IndianFactor.FII_OWNERSHIP: fii_return,
                IndianFactor.PROMOTER: promoter_return,
                IndianFactor.PSU: psu_return,
                IndianFactor.LIQUIDITY: liquidity_return,
                IndianFactor.EXPORT: export_return,
            },
        )

        self.factor_returns.append(factor_return)
        return factor_return

    def estimate_factor_covariance(
        self,
        shrinkage: float = 0.2,
    ) -> np.ndarray:
        """
        Estimate factor covariance matrix.

        Uses shrinkage toward diagonal for stability.

        Args:
            shrinkage: Shrinkage intensity (0-1)

        Returns:
            Factor covariance matrix
        """
        if not self.factor_returns:
            # Return typical covariance
            n_factors = len(self.factors)
            cov = np.eye(n_factors) * 0.01
            cov[0, 0] = 0.03  # Higher market variance
            self.factor_covariance = cov
            return cov

        # Build returns matrix
        returns_matrix = np.array([
            [fr.returns.get(f, 0.0) for f in self.factors]
            for fr in self.factor_returns
        ])

        # Sample covariance
        sample_cov = np.cov(returns_matrix.T)

        # Shrinkage target (diagonal)
        target = np.diag(np.diag(sample_cov))

        # Shrunk covariance
        self.factor_covariance = (1 - shrinkage) * sample_cov + shrinkage * target

        # Annualize
        self.factor_covariance *= self.TRADING_DAYS

        return self.factor_covariance

    def decompose_portfolio_risk(
        self,
        weights: np.ndarray,
        security_ids: list[str],
        specific_risks: Optional[np.ndarray] = None,
    ) -> FactorRiskDecomposition:
        """
        Decompose portfolio risk into factor and specific components.

        Args:
            weights: Portfolio weights
            security_ids: Security identifiers
            specific_risks: Residual volatilities (if None, uses stored)

        Returns:
            FactorRiskDecomposition with risk breakdown
        """
        n_securities = len(security_ids)
        n_factors = len(self.factors)

        # Build exposure matrix (n_securities x n_factors)
        B = np.zeros((n_securities, n_factors))
        residual_vars = np.zeros(n_securities)

        for i, sec_id in enumerate(security_ids):
            exposure = self.exposures.get(sec_id)
            if exposure:
                for j, factor in enumerate(self.factors):
                    B[i, j] = exposure.get_exposure(factor)
                residual_vars[i] = exposure.residual_volatility ** 2
            else:
                # Default: market beta = 1
                B[i, 0] = 1.0
                residual_vars[i] = 0.04  # 20% residual volatility

        if specific_risks is not None:
            residual_vars = specific_risks ** 2

        # Ensure factor covariance exists
        if self.factor_covariance is None:
            self.estimate_factor_covariance()

        F = self.factor_covariance

        # Portfolio factor exposure
        portfolio_betas = B.T @ weights  # (n_factors,)

        # Factor variance
        factor_variance = float(portfolio_betas @ F @ portfolio_betas)

        # Specific variance
        specific_variance = float(np.sum((weights ** 2) * residual_vars))

        # Total variance
        total_variance = factor_variance + specific_variance

        # Factor contributions
        factor_contributions = {}
        marginal_contributions = {}

        for j, factor in enumerate(self.factors):
            # Contribution: beta_j * (F @ portfolio_betas)[j]
            contrib = portfolio_betas[j] * (F @ portfolio_betas)[j]
            factor_contributions[factor] = float(contrib)

            # Marginal contribution: d(variance)/d(beta_j)
            marginal = 2 * (F @ portfolio_betas)[j]
            marginal_contributions[factor] = float(marginal)

        # R-squared (factor vs total)
        r_squared = factor_variance / total_variance if total_variance > 0 else 0

        return FactorRiskDecomposition(
            total_variance=total_variance,
            factor_variance=factor_variance,
            specific_variance=specific_variance,
            factor_contributions=factor_contributions,
            marginal_contributions=marginal_contributions,
            r_squared=r_squared,
        )

    def expected_return(
        self,
        security_id: str,
        factor_premiums: Optional[dict[IndianFactor, float]] = None,
    ) -> float:
        """
        Compute expected return from factor model.

        Args:
            security_id: Security identifier
            factor_premiums: Factor risk premiums (default: typical)

        Returns:
            Expected annual return
        """
        exposure = self.exposures.get(security_id)
        if not exposure:
            return self.RISK_FREE_RATE + 0.08  # Default market return

        if factor_premiums is None:
            factor_premiums = {
                f: INDIAN_FACTORS[f]["typical_premium"]
                for f in self.factors
            }

        expected = self.RISK_FREE_RATE
        for factor in self.factors:
            beta = exposure.get_exposure(factor)
            premium = factor_premiums.get(factor, 0.0)
            expected += beta * premium

        return expected

    def portfolio_expected_return(
        self,
        weights: np.ndarray,
        security_ids: list[str],
        factor_premiums: Optional[dict[IndianFactor, float]] = None,
    ) -> float:
        """
        Compute portfolio expected return.

        Args:
            weights: Portfolio weights
            security_ids: Security identifiers
            factor_premiums: Factor risk premiums

        Returns:
            Portfolio expected annual return
        """
        total_return = 0.0
        for i, sec_id in enumerate(security_ids):
            sec_return = self.expected_return(sec_id, factor_premiums)
            total_return += weights[i] * sec_return
        return total_return

    def style_analysis(
        self,
        security_id: str,
    ) -> dict:
        """
        Perform style analysis for a security.

        Categorizes security based on factor exposures.

        Args:
            security_id: Security identifier

        Returns:
            Style characteristics
        """
        exposure = self.exposures.get(security_id)
        if not exposure:
            return {"error": "No exposure data available"}

        styles = []

        # Size
        size_beta = exposure.get_exposure(IndianFactor.SIZE)
        if size_beta > 0.3:
            styles.append("Small Cap")
        elif size_beta < -0.3:
            styles.append("Large Cap")
        else:
            styles.append("Mid Cap")

        # Value/Growth
        value_beta = exposure.get_exposure(IndianFactor.VALUE)
        if value_beta > 0.2:
            styles.append("Value")
        elif value_beta < -0.2:
            styles.append("Growth")
        else:
            styles.append("Blend")

        # Quality
        quality_beta = exposure.get_exposure(IndianFactor.QUALITY)
        if quality_beta > 0.2:
            styles.append("High Quality")

        # Momentum
        mom_beta = exposure.get_exposure(IndianFactor.MOMENTUM)
        if mom_beta > 0.3:
            styles.append("Momentum")

        # Low Vol
        vol_beta = exposure.get_exposure(IndianFactor.LOW_VOL)
        if vol_beta > 0.2:
            styles.append("Low Volatility")
        elif vol_beta < -0.2:
            styles.append("High Beta")

        # FII favorite
        fii_beta = exposure.get_exposure(IndianFactor.FII_OWNERSHIP)
        if fii_beta > 0.3:
            styles.append("FII Favorite")

        # PSU
        psu_beta = exposure.get_exposure(IndianFactor.PSU)
        if psu_beta > 0.3:
            styles.append("PSU")

        # Export
        export_beta = exposure.get_exposure(IndianFactor.EXPORT)
        if export_beta > 0.3:
            styles.append("Export-Oriented")

        return {
            "security_id": security_id,
            "symbol": exposure.symbol,
            "styles": styles,
            "market_beta": exposure.market_beta,
            "r_squared": exposure.r_squared,
            "key_exposures": {
                k.value: v for k, v in exposure.exposures.items()
                if abs(v) > 0.2
            },
        }

    def get_factor_summary(self) -> dict:
        """Get summary of all factors."""
        return {
            factor.value: {
                "name": INDIAN_FACTORS[factor]["name"],
                "description": INDIAN_FACTORS[factor]["description"],
                "typical_premium": INDIAN_FACTORS[factor]["typical_premium"],
                "typical_volatility": INDIAN_FACTORS[factor]["typical_volatility"],
            }
            for factor in self.factors
        }
