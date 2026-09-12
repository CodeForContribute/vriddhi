"""
HMM-Based Market Regime Detection for Indian Markets.

Detects market regimes using Hidden Markov Models trained on
Indian market-specific features like India VIX, FII/DII flows,
and market breadth indicators.

Regimes:
- Bull-LowVol: Strong uptrend with low volatility (risk-on)
- Bull-HighVol: Uptrend with elevated volatility (cautious)
- Bear-LowVol: Downtrend with low volatility (grinding lower)
- Bear-HighVol: Downtrend with high volatility (panic)
- Crisis: Extreme stress, correlations spike (capital preservation)
"""

from dataclasses import dataclass
from datetime import date
from enum import Enum

import numpy as np
import structlog

from vriddhi.config import get_settings

logger = structlog.get_logger(__name__)

# The one configured rate - see vriddhi.config.IndianMarketSettings.
RISK_FREE_RATE = get_settings().market.risk_free_rate
TRADING_DAYS = get_settings().market.trading_days_per_year


class MarketRegime(Enum):
    """Market regime classification."""

    BULL_LOW_VOL = "bull_low_vol"
    BULL_HIGH_VOL = "bull_high_vol"
    BEAR_LOW_VOL = "bear_low_vol"
    BEAR_HIGH_VOL = "bear_high_vol"
    CRISIS = "crisis"

    @property
    def display_name(self) -> str:
        """Human-readable regime name."""
        names = {
            "bull_low_vol": "Bull Market (Low Volatility)",
            "bull_high_vol": "Bull Market (High Volatility)",
            "bear_low_vol": "Bear Market (Low Volatility)",
            "bear_high_vol": "Bear Market (High Volatility)",
            "crisis": "Crisis",
        }
        return names.get(self.value, self.value)

    @property
    def risk_level(self) -> str:
        """Risk level associated with regime."""
        levels = {
            "bull_low_vol": "Low",
            "bull_high_vol": "Medium",
            "bear_low_vol": "Medium",
            "bear_high_vol": "High",
            "crisis": "Extreme",
        }
        return levels.get(self.value, "Unknown")

    @property
    def recommended_equity_allocation(self) -> float:
        """Suggested equity allocation for regime."""
        allocations = {
            "bull_low_vol": 0.80,
            "bull_high_vol": 0.65,
            "bear_low_vol": 0.50,
            "bear_high_vol": 0.35,
            "crisis": 0.20,
        }
        return allocations.get(self.value, 0.50)


@dataclass
class RegimeFeatures:
    """Features used for regime detection."""

    # Volatility indicators
    nifty_volatility_20d: float  # 20-day realized volatility
    india_vix: float  # India VIX (implied volatility)
    vix_percentile: float  # VIX percentile (0-100)

    # Flow indicators
    fii_flow_5d: float  # 5-day FII flow (normalized)
    dii_flow_5d: float  # 5-day DII flow (normalized)
    net_flow_5d: float  # Net FII+DII flow

    # Market breadth
    advance_decline_ratio: float  # Advance/Decline ratio
    percent_above_200dma: float  # % stocks above 200 DMA
    sector_dispersion: float  # Cross-sector return dispersion

    # Global factors
    nifty_sp500_correlation: float  # Rolling correlation
    inr_usd_change_5d: float  # INR/USD change
    crude_change_5d: float  # Brent crude change

    # Momentum indicators
    nifty_return_20d: float  # 20-day Nifty return
    nifty_return_60d: float  # 60-day Nifty return

    def to_array(self) -> np.ndarray:
        """Convert to numpy array for HMM input."""
        return np.array(
            [
                self.nifty_volatility_20d,
                self.india_vix,
                self.vix_percentile,
                self.fii_flow_5d,
                self.dii_flow_5d,
                self.net_flow_5d,
                self.advance_decline_ratio,
                self.percent_above_200dma,
                self.sector_dispersion,
                self.nifty_sp500_correlation,
                self.inr_usd_change_5d,
                self.crude_change_5d,
                self.nifty_return_20d,
                self.nifty_return_60d,
            ]
        )

    @classmethod
    def feature_names(cls) -> list[str]:
        """Get feature names in order."""
        return [
            "nifty_volatility_20d",
            "india_vix",
            "vix_percentile",
            "fii_flow_5d",
            "dii_flow_5d",
            "net_flow_5d",
            "advance_decline_ratio",
            "percent_above_200dma",
            "sector_dispersion",
            "nifty_sp500_correlation",
            "inr_usd_change_5d",
            "crude_change_5d",
            "nifty_return_20d",
            "nifty_return_60d",
        ]


@dataclass
class RegimePrediction:
    """Regime prediction result."""

    regime: MarketRegime
    probability: float
    all_probabilities: dict[MarketRegime, float]
    confidence: str  # "high", "medium", "low"
    prediction_date: date
    features_used: RegimeFeatures | None = None

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "regime": self.regime.value,
            "regime_display": self.regime.display_name,
            "probability": self.probability,
            "all_probabilities": {k.value: v for k, v in self.all_probabilities.items()},
            "confidence": self.confidence,
            "risk_level": self.regime.risk_level,
            "recommended_equity": self.regime.recommended_equity_allocation,
            "prediction_date": self.prediction_date.isoformat(),
        }


@dataclass
class RegimeStatistics:
    """Statistics for a specific regime."""

    regime: MarketRegime
    mean_return_daily: float
    volatility_daily: float
    mean_return_annual: float
    volatility_annual: float
    sharpe_ratio: float
    max_drawdown: float
    avg_duration_days: float
    correlation_matrix: np.ndarray | None = None
    typical_fii_flow: float = 0.0
    typical_vix: float = 0.0

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "regime": self.regime.value,
            "mean_return_daily": self.mean_return_daily,
            "volatility_daily": self.volatility_daily,
            "mean_return_annual": self.mean_return_annual,
            "volatility_annual": self.volatility_annual,
            "sharpe_ratio": self.sharpe_ratio,
            "max_drawdown": self.max_drawdown,
            "avg_duration_days": self.avg_duration_days,
            "typical_fii_flow": self.typical_fii_flow,
            "typical_vix": self.typical_vix,
        }


class RegimeDetector:
    """
    HMM-based market regime detector for Indian markets.

    Uses Gaussian Hidden Markov Model to classify market conditions
    into 5 distinct regimes based on volatility, flows, and breadth.
    """

    N_REGIMES = 5
    REGIME_ORDER = [
        MarketRegime.BULL_LOW_VOL,
        MarketRegime.BULL_HIGH_VOL,
        MarketRegime.BEAR_LOW_VOL,
        MarketRegime.BEAR_HIGH_VOL,
        MarketRegime.CRISIS,
    ]

    # Feature standardization parameters (fitted on historical data)
    DEFAULT_FEATURE_MEANS = np.array(
        [
            0.15,  # nifty_volatility_20d
            18.0,  # india_vix
            50.0,  # vix_percentile
            0.0,  # fii_flow_5d
            0.0,  # dii_flow_5d
            0.0,  # net_flow_5d
            1.0,  # advance_decline_ratio
            50.0,  # percent_above_200dma
            0.02,  # sector_dispersion
            0.6,  # nifty_sp500_correlation
            0.0,  # inr_usd_change_5d
            0.0,  # crude_change_5d
            0.01,  # nifty_return_20d
            0.03,  # nifty_return_60d
        ]
    )

    DEFAULT_FEATURE_STDS = np.array(
        [
            0.08,  # nifty_volatility_20d
            8.0,  # india_vix
            25.0,  # vix_percentile
            1.0,  # fii_flow_5d
            1.0,  # dii_flow_5d
            1.5,  # net_flow_5d
            0.3,  # advance_decline_ratio
            20.0,  # percent_above_200dma
            0.015,  # sector_dispersion
            0.2,  # nifty_sp500_correlation
            0.02,  # inr_usd_change_5d
            0.05,  # crude_change_5d
            0.05,  # nifty_return_20d
            0.10,  # nifty_return_60d
        ]
    )

    def __init__(
        self,
        n_regimes: int = 5,
        random_state: int = 42,
    ):
        """
        Initialize regime detector.

        Args:
            n_regimes: Number of regimes to detect
            random_state: Random seed for reproducibility
        """
        self.n_regimes = n_regimes
        self.random_state = random_state
        self.hmm = None
        self.is_fitted = False
        self.feature_means = self.DEFAULT_FEATURE_MEANS.copy()
        self.feature_stds = self.DEFAULT_FEATURE_STDS.copy()
        self.regime_statistics: dict[MarketRegime, RegimeStatistics] = {}
        self.logger = logger.bind(component="RegimeDetector")

    def fit(
        self,
        features: np.ndarray,
        returns: np.ndarray | None = None,
        n_iter: int = 100,
    ) -> "RegimeDetector":
        """
        Fit HMM on historical feature data.

        Args:
            features: Feature matrix of shape (n_samples, n_features)
            returns: Optional return series for computing regime statistics
            n_iter: Maximum iterations for EM algorithm

        Returns:
            Self for chaining
        """
        try:
            from hmmlearn.hmm import GaussianHMM
        except ImportError:
            self.logger.warning("hmmlearn not installed, using rule-based fallback")
            self.is_fitted = True
            return self

        # Standardize features
        self.feature_means = np.mean(features, axis=0)
        self.feature_stds = np.std(features, axis=0)
        self.feature_stds[self.feature_stds < 1e-6] = 1.0  # Avoid division by zero

        features_scaled = (features - self.feature_means) / self.feature_stds

        # Initialize and fit HMM
        self.hmm = GaussianHMM(
            n_components=self.n_regimes,
            covariance_type="full",
            n_iter=n_iter,
            random_state=self.random_state,
        )

        self.hmm.fit(features_scaled)
        self.is_fitted = True

        # Compute regime statistics if returns provided
        if returns is not None:
            self._compute_regime_statistics(features_scaled, returns)

        self.logger.info(
            "hmm_fitted",
            n_regimes=self.n_regimes,
            n_samples=len(features),
            converged=self.hmm.monitor_.converged,
        )

        return self

    def predict_regime(
        self,
        features: RegimeFeatures,
        prediction_date: date | None = None,
    ) -> RegimePrediction:
        """
        Predict current market regime.

        Args:
            features: Current market features
            prediction_date: Date of prediction

        Returns:
            RegimePrediction with regime and probabilities
        """
        prediction_date = prediction_date or date.today()
        features_array = features.to_array().reshape(1, -1)

        if self.hmm is not None and self.is_fitted:
            # Standardize features
            features_scaled = (features_array - self.feature_means) / self.feature_stds

            # Get state probabilities
            probs = self.hmm.predict_proba(features_scaled)[0]

            # Map to regimes
            regime_probs = {
                regime: float(probs[i])
                for i, regime in enumerate(self.REGIME_ORDER[: self.n_regimes])
            }

            # Get most likely regime
            best_idx = np.argmax(probs)
            best_regime = self.REGIME_ORDER[best_idx]
            best_prob = float(probs[best_idx])
        else:
            # Rule-based fallback
            best_regime, regime_probs = self._rule_based_prediction(features)
            best_prob = regime_probs[best_regime]

        # Determine confidence
        if best_prob >= 0.7:
            confidence = "high"
        elif best_prob >= 0.5:
            confidence = "medium"
        else:
            confidence = "low"

        return RegimePrediction(
            regime=best_regime,
            probability=best_prob,
            all_probabilities=regime_probs,
            confidence=confidence,
            prediction_date=prediction_date,
            features_used=features,
        )

    def _rule_based_prediction(
        self,
        features: RegimeFeatures,
    ) -> tuple[MarketRegime, dict[MarketRegime, float]]:
        """
        Rule-based regime classification fallback.

        Uses simple rules based on VIX and returns.
        """
        # High volatility threshold
        high_vol = features.india_vix > 22 or features.nifty_volatility_20d > 0.20

        # Bull/bear based on returns
        bull_market = features.nifty_return_20d > 0 and features.nifty_return_60d > 0

        # Crisis detection
        crisis = (
            features.india_vix > 35
            or features.nifty_volatility_20d > 0.35
            or features.nifty_return_20d < -0.10
        )

        # Determine regime
        if crisis:
            regime = MarketRegime.CRISIS
            probs = {
                MarketRegime.CRISIS: 0.7,
                MarketRegime.BEAR_HIGH_VOL: 0.2,
                MarketRegime.BEAR_LOW_VOL: 0.05,
                MarketRegime.BULL_HIGH_VOL: 0.03,
                MarketRegime.BULL_LOW_VOL: 0.02,
            }
        elif bull_market and not high_vol:
            regime = MarketRegime.BULL_LOW_VOL
            probs = {
                MarketRegime.BULL_LOW_VOL: 0.6,
                MarketRegime.BULL_HIGH_VOL: 0.25,
                MarketRegime.BEAR_LOW_VOL: 0.1,
                MarketRegime.BEAR_HIGH_VOL: 0.03,
                MarketRegime.CRISIS: 0.02,
            }
        elif bull_market and high_vol:
            regime = MarketRegime.BULL_HIGH_VOL
            probs = {
                MarketRegime.BULL_HIGH_VOL: 0.55,
                MarketRegime.BULL_LOW_VOL: 0.25,
                MarketRegime.BEAR_HIGH_VOL: 0.1,
                MarketRegime.BEAR_LOW_VOL: 0.05,
                MarketRegime.CRISIS: 0.05,
            }
        elif not bull_market and not high_vol:
            regime = MarketRegime.BEAR_LOW_VOL
            probs = {
                MarketRegime.BEAR_LOW_VOL: 0.55,
                MarketRegime.BEAR_HIGH_VOL: 0.2,
                MarketRegime.BULL_LOW_VOL: 0.15,
                MarketRegime.BULL_HIGH_VOL: 0.07,
                MarketRegime.CRISIS: 0.03,
            }
        else:
            regime = MarketRegime.BEAR_HIGH_VOL
            probs = {
                MarketRegime.BEAR_HIGH_VOL: 0.5,
                MarketRegime.BEAR_LOW_VOL: 0.2,
                MarketRegime.CRISIS: 0.15,
                MarketRegime.BULL_HIGH_VOL: 0.1,
                MarketRegime.BULL_LOW_VOL: 0.05,
            }

        return regime, probs

    def _compute_regime_statistics(
        self,
        features_scaled: np.ndarray,
        returns: np.ndarray,
    ) -> None:
        """Compute statistics for each regime."""
        if self.hmm is None:
            return

        # Get regime sequence
        states = self.hmm.predict(features_scaled)

        for i, regime in enumerate(self.REGIME_ORDER[: self.n_regimes]):
            mask = states == i
            if not np.any(mask):
                continue

            regime_returns = returns[mask]

            # Daily statistics
            mean_daily = float(np.mean(regime_returns))
            vol_daily = float(np.std(regime_returns))

            # Annualized
            mean_annual = mean_daily * TRADING_DAYS
            vol_annual = vol_daily * np.sqrt(TRADING_DAYS)

            # Sharpe ratio, excess of the configured risk-free rate
            rf_daily = RISK_FREE_RATE / TRADING_DAYS
            sharpe = (mean_daily - rf_daily) / vol_daily if vol_daily > 0 else 0

            # Max drawdown
            cumulative = np.cumprod(1 + regime_returns)
            running_max = np.maximum.accumulate(cumulative)
            drawdowns = (cumulative - running_max) / running_max
            max_dd = float(np.min(drawdowns))

            # Average duration
            transitions = np.diff(mask.astype(int))
            starts = np.where(transitions == 1)[0]
            ends = np.where(transitions == -1)[0]

            if len(starts) > 0 and len(ends) > 0:
                if starts[0] > ends[0]:
                    ends = ends[1:]
                if len(starts) > len(ends):
                    starts = starts[:-1]
                durations = ends - starts
                avg_duration = float(np.mean(durations)) if len(durations) > 0 else 0
            else:
                avg_duration = float(np.sum(mask))

            self.regime_statistics[regime] = RegimeStatistics(
                regime=regime,
                mean_return_daily=mean_daily,
                volatility_daily=vol_daily,
                mean_return_annual=mean_annual,
                volatility_annual=vol_annual,
                sharpe_ratio=sharpe,
                max_drawdown=max_dd,
                avg_duration_days=avg_duration,
            )

    def get_regime_statistics(self, regime: MarketRegime) -> RegimeStatistics | None:
        """Get statistics for a specific regime."""
        return self.regime_statistics.get(regime)

    def get_regime_history(
        self,
        features: np.ndarray,
        dates: list[date] | None = None,
    ) -> list[dict]:
        """
        Get historical regime sequence.

        Args:
            features: Feature matrix
            dates: Optional list of dates

        Returns:
            List of regime assignments with dates
        """
        if self.hmm is None:
            return []

        features_scaled = (features - self.feature_means) / self.feature_stds
        states = self.hmm.predict(features_scaled)
        probs = self.hmm.predict_proba(features_scaled)

        history = []
        for i, state in enumerate(states):
            regime = self.REGIME_ORDER[state]
            entry = {
                "index": i,
                "regime": regime.value,
                "regime_display": regime.display_name,
                "probability": float(probs[i, state]),
            }
            if dates and i < len(dates):
                entry["date"] = dates[i].isoformat()
            history.append(entry)

        return history

    def get_transition_matrix(self) -> np.ndarray | None:
        """Get regime transition probability matrix."""
        if self.hmm is None:
            return None
        return self.hmm.transmat_

    def get_transition_probabilities(self) -> dict | None:
        """Get transition probabilities in readable format."""
        trans_matrix = self.get_transition_matrix()
        if trans_matrix is None:
            return None

        result = {}
        for i, from_regime in enumerate(self.REGIME_ORDER[: self.n_regimes]):
            result[from_regime.value] = {
                to_regime.value: float(trans_matrix[i, j])
                for j, to_regime in enumerate(self.REGIME_ORDER[: self.n_regimes])
            }
        return result

    def compute_features_from_data(
        self,
        nifty_prices: np.ndarray,
        india_vix: np.ndarray,
        fii_flows: np.ndarray,
        dii_flows: np.ndarray,
        advances: np.ndarray,
        declines: np.ndarray,
        sp500_returns: np.ndarray | None = None,
        inr_usd: np.ndarray | None = None,
        crude_prices: np.ndarray | None = None,
        sector_prices: dict[str, np.ndarray] | None = None,
    ) -> list[RegimeFeatures]:
        """
        Compute regime features from raw market data.

        Args:
            nifty_prices: Nifty 50 closing prices
            india_vix: India VIX values
            fii_flows: Daily FII flows
            dii_flows: Daily DII flows
            advances: Daily advancing stocks
            declines: Daily declining stocks
            sp500_returns: S&P 500 returns (optional)
            inr_usd: INR/USD exchange rate (optional)
            crude_prices: Brent crude prices (optional)
            sector_prices: Dict of sector index prices (optional)
                Keys: sector names (e.g., "NIFTY_IT", "NIFTY_BANK", "NIFTY_PHARMA")
                Values: numpy arrays of prices aligned with nifty_prices

        Returns:
            List of RegimeFeatures for each valid day
        """
        n = len(nifty_prices)
        features_list = []

        # Compute returns
        nifty_returns = np.diff(np.log(nifty_prices))

        for i in range(60, n):  # Need 60 days of history
            # 20-day realized volatility
            vol_20d = float(np.std(nifty_returns[i - 20 : i]) * np.sqrt(252))

            # VIX percentile
            vix_history = india_vix[:i]
            vix_pctl = float(np.sum(vix_history < india_vix[i]) / len(vix_history) * 100)

            # 5-day flows (normalized by mean absolute flow)
            fii_5d = float(np.sum(fii_flows[i - 5 : i]))
            dii_5d = float(np.sum(dii_flows[i - 5 : i]))
            flow_scale = np.mean(np.abs(fii_flows[:i])) + 1e-6
            fii_5d_norm = fii_5d / flow_scale
            dii_5d_norm = dii_5d / flow_scale

            # Advance/decline ratio
            ad_ratio = float(advances[i] / (declines[i] + 1))

            # Estimate % above 200 DMA (approximation)
            ma_200 = np.mean(nifty_prices[max(0, i - 200) : i])
            pct_above_200 = 50 + (nifty_prices[i] / ma_200 - 1) * 100

            # Sector dispersion: cross-sectoral return dispersion
            # Measures how different sectors are moving relative to each other
            if sector_prices is not None and len(sector_prices) >= 3:
                # Calculate 20-day returns for each sector
                sector_returns_20d = []
                for _sector_name, prices in sector_prices.items():
                    if len(prices) > i:
                        sector_ret = np.diff(np.log(prices))
                        if len(sector_ret) >= i:
                            # Sum of log returns over 20 days
                            sector_returns_20d.append(float(np.sum(sector_ret[i - 20 : i])))

                if len(sector_returns_20d) >= 3:
                    # Sector dispersion = std dev of sector returns
                    # High dispersion indicates divergent sector performance
                    sector_disp = float(np.std(sector_returns_20d))
                else:
                    # Fall back to Nifty volatility as proxy
                    sector_disp = float(np.std(nifty_returns[i - 20 : i]))
            else:
                # Fallback: use Nifty volatility as a proxy for market dispersion
                # This underestimates true sector dispersion but provides continuity
                sector_disp = float(np.std(nifty_returns[i - 20 : i]))

            # Correlation with S&P 500
            if sp500_returns is not None and len(sp500_returns) > i:
                corr = float(
                    np.corrcoef(nifty_returns[i - 20 : i], sp500_returns[i - 20 : i])[0, 1]
                )
            else:
                corr = 0.6

            # INR/USD change
            if inr_usd is not None and len(inr_usd) > i:
                inr_change = float(inr_usd[i] / inr_usd[i - 5] - 1)
            else:
                inr_change = 0.0

            # Crude change
            if crude_prices is not None and len(crude_prices) > i:
                crude_change = float(crude_prices[i] / crude_prices[i - 5] - 1)
            else:
                crude_change = 0.0

            # Returns
            ret_20d = float(np.sum(nifty_returns[i - 20 : i]))
            ret_60d = float(np.sum(nifty_returns[i - 60 : i]))

            features = RegimeFeatures(
                nifty_volatility_20d=vol_20d,
                india_vix=float(india_vix[i]),
                vix_percentile=vix_pctl,
                fii_flow_5d=fii_5d_norm,
                dii_flow_5d=dii_5d_norm,
                net_flow_5d=fii_5d_norm + dii_5d_norm,
                advance_decline_ratio=ad_ratio,
                percent_above_200dma=pct_above_200,
                sector_dispersion=sector_disp,
                nifty_sp500_correlation=corr,
                inr_usd_change_5d=inr_change,
                crude_change_5d=crude_change,
                nifty_return_20d=ret_20d,
                nifty_return_60d=ret_60d,
            )
            features_list.append(features)

        return features_list

    def get_regime_summary(self) -> dict:
        """Get summary of all regimes and their characteristics."""
        summary = {}
        for regime in self.REGIME_ORDER[: self.n_regimes]:
            stats = self.regime_statistics.get(regime)
            summary[regime.value] = {
                "display_name": regime.display_name,
                "risk_level": regime.risk_level,
                "recommended_equity": regime.recommended_equity_allocation,
                "statistics": stats.to_dict() if stats else None,
            }
        return summary
