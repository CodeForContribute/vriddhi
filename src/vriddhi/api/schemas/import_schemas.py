"""
Import Schema Definitions.

Pydantic schemas for portfolio import API endpoints.
"""

from datetime import date
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field


class BrokerFormat(str, Enum):
    """Supported broker export formats."""

    # Must mirror vriddhi.services.import_service.BrokerFormat: auto-detect
    # returns one of those values and the response model rejects anything it
    # does not know, which turned a detected Kotak file into a 400.
    ZERODHA = "zerodha"
    GROWW = "groww"
    UPSTOX = "upstox"
    ANGEL_ONE = "angel_one"
    ICICI_DIRECT = "icici_direct"
    HDFC_SECURITIES = "hdfc_securities"
    KOTAK_SECURITIES = "kotak_securities"
    GENERIC = "generic"
    AUTO_DETECT = "auto_detect"


class ImportStatus(str, Enum):
    """Status of individual import rows."""

    VALID = "valid"
    DUPLICATE = "duplicate"
    INVALID = "invalid"
    WARNING = "warning"


class ImportedHoldingResponse(BaseModel):
    """Parsed holding from import preview."""

    symbol: str
    quantity: str  # String for Decimal
    average_price: str  # String for Decimal
    isin: str | None = None
    exchange: str = "NSE"
    name: str | None = None
    purchase_date: date | None = None
    current_price: str | None = None  # String for Decimal
    row_number: int
    status: ImportStatus
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    hash_key: str = ""

    class Config:
        from_attributes = True


class ImportPreviewResponse(BaseModel):
    """Response for import preview endpoint."""

    broker_format: BrokerFormat
    total_rows: int = 0
    valid_count: int = 0
    duplicate_count: int = 0
    invalid_count: int = 0
    warning_count: int = 0
    has_errors: bool = False
    has_warnings: bool = False
    errors: list[str] = Field(default_factory=list)
    holdings: list[ImportedHoldingResponse] = Field(default_factory=list)

    class Config:
        from_attributes = True


class ImportHoldingItem(BaseModel):
    """Single holding for import confirmation."""

    symbol: str
    quantity: Decimal = Field(..., gt=0, description="Quantity to import")
    average_price: Decimal = Field(..., gt=0, description="Average purchase price")
    isin: str | None = None
    exchange: str = Field(default="NSE", pattern="^(NSE|BSE)$")
    name: str | None = None
    purchase_date: date | None = None
    hash_key: str | None = None


class ImportConfirmRequest(BaseModel):
    """Request to confirm and execute import."""

    holdings: list[ImportHoldingItem] = Field(
        ..., min_length=1, description="List of holdings to import"
    )
    replace_existing: bool = Field(
        default=False, description="Replace existing holdings with same symbol"
    )
    create_tax_lots: bool = Field(default=True, description="Create tax lots for imported holdings")


class ImportedHoldingResult(BaseModel):
    """Result of individual holding import."""

    symbol: str
    status: str  # "created", "updated", "skipped", "error"
    holding_id: str | None = None
    tax_lot_id: str | None = None
    message: str | None = None


class ImportConfirmResponse(BaseModel):
    """Response after import execution."""

    portfolio_id: str
    total_imported: int = 0
    total_updated: int = 0
    total_skipped: int = 0
    total_errors: int = 0
    results: list[ImportedHoldingResult] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class SupportedFormatsResponse(BaseModel):
    """List of supported import formats."""

    formats: list[dict] = Field(
        default_factory=lambda: [
            {
                "id": "zerodha",
                "name": "Zerodha",
                "description": "Zerodha Console holdings export (CSV)",
                "file_types": [".csv"],
                "sample_columns": ["Instrument", "Qty.", "Avg. cost", "LTP"],
            },
            {
                "id": "groww",
                "name": "Groww",
                "description": "Groww holdings export (CSV)",
                "file_types": [".csv"],
                "sample_columns": ["Stock Symbol", "Quantity", "Avg Price", "Current Price"],
            },
            {
                "id": "upstox",
                "name": "Upstox",
                "description": "Upstox holdings export (CSV)",
                "file_types": [".csv"],
                "sample_columns": ["Trading Symbol", "Quantity", "Average Price", "Last Price"],
            },
            {
                "id": "angel_one",
                "name": "Angel One",
                "description": "Angel One holdings export (CSV)",
                "file_types": [".csv"],
                "sample_columns": ["Symbol", "Qty", "Avg Price", "CMP"],
            },
            {
                "id": "icici_direct",
                "name": "ICICI Direct",
                "description": "ICICI Direct holdings export (CSV/Excel)",
                "file_types": [".csv", ".xlsx"],
                "sample_columns": ["Stock Name", "Qty", "Avg Buy Price", "Current Price"],
            },
            {
                "id": "generic",
                "name": "Generic",
                "description": "Standard format with symbol, quantity, price columns",
                "file_types": [".csv", ".xlsx"],
                "sample_columns": ["symbol", "quantity", "average_price"],
            },
        ]
    )
