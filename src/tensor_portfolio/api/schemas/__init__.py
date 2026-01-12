"""
API Schema Definitions.

Pydantic models for request/response serialization.
"""

from tensor_portfolio.api.schemas.auth import (
    UserCreate,
    UserLogin,
    UserResponse,
    TokenResponse,
    TokenRefresh,
    PasswordReset,
    PasswordResetConfirm,
)
from tensor_portfolio.api.schemas.portfolio import (
    PortfolioCreate,
    PortfolioUpdate,
    PortfolioResponse,
    PortfolioListResponse,
    HoldingResponse,
    HoldingsImport,
    PerformanceResponse,
)
from tensor_portfolio.api.schemas.optimization import (
    OptimizationRequest,
    OptimizationConstraints,
    OptimizationResponse,
    OptimizationStatus,
    BacktestRequest,
    BacktestResponse,
)
from tensor_portfolio.api.schemas.risk import (
    RegimeResponse,
    RiskMetricsResponse,
    FactorExposureResponse,
    StressTestResponse,
    CorrelationResponse,
)
from tensor_portfolio.api.schemas.sync import (
    SyncStatus,
    SyncType,
    SyncTriggerRequest,
    SyncProgressResponse,
    SyncResultResponse,
    SyncStatusResponse,
    SyncHistoryResponse,
    PriceSyncResult,
    HoldingValuation,
    PortfolioValuationSummary,
    CorporateActionSync,
)
from tensor_portfolio.api.schemas.import_schemas import (
    BrokerFormat,
    ImportStatus,
    ImportedHoldingResponse,
    ImportPreviewResponse,
    ImportHoldingItem,
    ImportConfirmRequest,
    ImportedHoldingResult,
    ImportConfirmResponse,
    SupportedFormatsResponse,
)

__all__ = [
    # Auth
    "UserCreate",
    "UserLogin",
    "UserResponse",
    "TokenResponse",
    "TokenRefresh",
    "PasswordReset",
    "PasswordResetConfirm",
    # Portfolio
    "PortfolioCreate",
    "PortfolioUpdate",
    "PortfolioResponse",
    "PortfolioListResponse",
    "HoldingResponse",
    "HoldingsImport",
    "PerformanceResponse",
    # Optimization
    "OptimizationRequest",
    "OptimizationConstraints",
    "OptimizationResponse",
    "OptimizationStatus",
    "BacktestRequest",
    "BacktestResponse",
    # Risk
    "RegimeResponse",
    "RiskMetricsResponse",
    "FactorExposureResponse",
    "StressTestResponse",
    "CorrelationResponse",
    # Sync
    "SyncStatus",
    "SyncType",
    "SyncTriggerRequest",
    "SyncProgressResponse",
    "SyncResultResponse",
    "SyncStatusResponse",
    "SyncHistoryResponse",
    "PriceSyncResult",
    "HoldingValuation",
    "PortfolioValuationSummary",
    "CorporateActionSync",
    # Import
    "BrokerFormat",
    "ImportStatus",
    "ImportedHoldingResponse",
    "ImportPreviewResponse",
    "ImportHoldingItem",
    "ImportConfirmRequest",
    "ImportedHoldingResult",
    "ImportConfirmResponse",
    "SupportedFormatsResponse",
]
