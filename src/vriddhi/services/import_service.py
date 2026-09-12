"""
Portfolio Import Service.

Handles importing portfolio holdings from various broker export formats.
Supports CSV and Excel files from Zerodha, Groww, Upstox, and generic formats.
"""

import csv
import hashlib
import io
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from enum import Enum
from uuid import UUID

import structlog

logger = structlog.get_logger(__name__)


class BrokerFormat(str, Enum):
    """Supported broker export formats."""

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


@dataclass
class ImportedHolding:
    """Parsed holding from import file."""

    # Required fields
    symbol: str
    quantity: Decimal
    average_price: Decimal

    # Optional fields
    isin: str | None = None
    exchange: str = "NSE"
    name: str | None = None
    purchase_date: date | None = None
    current_price: Decimal | None = None

    # Metadata
    row_number: int = 0
    status: ImportStatus = ImportStatus.VALID
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    # For duplicate detection
    hash_key: str = ""
    existing_holding_id: UUID | None = None

    def __post_init__(self):
        """Generate hash key for duplicate detection."""
        if not self.hash_key:
            # Hash based on symbol, exchange, and purchase date
            key_parts = [self.symbol.upper(), self.exchange.upper()]
            if self.purchase_date:
                key_parts.append(self.purchase_date.isoformat())
            self.hash_key = hashlib.md5("_".join(key_parts).encode()).hexdigest()[:16]

    def to_dict(self) -> dict:
        """Convert to dictionary for API response."""
        return {
            "symbol": self.symbol,
            "quantity": str(self.quantity),
            "average_price": str(self.average_price),
            "isin": self.isin,
            "exchange": self.exchange,
            "name": self.name,
            "purchase_date": self.purchase_date.isoformat() if self.purchase_date else None,
            "current_price": str(self.current_price) if self.current_price else None,
            "row_number": self.row_number,
            "status": self.status.value,
            "errors": self.errors,
            "warnings": self.warnings,
            "hash_key": self.hash_key,
        }


@dataclass
class ImportResult:
    """Result of import parsing operation."""

    broker_format: BrokerFormat
    total_rows: int = 0
    valid_count: int = 0
    duplicate_count: int = 0
    invalid_count: int = 0
    warning_count: int = 0
    holdings: list[ImportedHolding] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def has_errors(self) -> bool:
        """Check if there are any parsing errors."""
        return len(self.errors) > 0 or self.invalid_count > 0

    @property
    def has_warnings(self) -> bool:
        """Check if there are any warnings."""
        return self.warning_count > 0

    def to_dict(self) -> dict:
        """Convert to dictionary for API response."""
        return {
            "broker_format": self.broker_format.value,
            "total_rows": self.total_rows,
            "valid_count": self.valid_count,
            "duplicate_count": self.duplicate_count,
            "invalid_count": self.invalid_count,
            "warning_count": self.warning_count,
            "has_errors": self.has_errors,
            "has_warnings": self.has_warnings,
            "errors": self.errors,
            "holdings": [h.to_dict() for h in self.holdings],
        }


class BrokerParser(ABC):
    """Abstract base class for broker-specific parsers."""

    @property
    @abstractmethod
    def broker_format(self) -> BrokerFormat:
        """Return the broker format this parser handles."""
        pass

    @property
    @abstractmethod
    def expected_columns(self) -> list[str]:
        """Return list of expected column names."""
        pass

    @abstractmethod
    def parse_row(self, row: dict, row_number: int) -> ImportedHolding:
        """Parse a single row into ImportedHolding."""
        pass

    def can_parse(self, headers: list[str]) -> bool:
        """Check if this parser can handle the given headers."""
        return self.match_score(headers) >= 0.6

    def match_score(self, headers: list[str]) -> float:
        """Fraction of this parser's expected columns present in the file."""
        expected = [e.lower() for e in self.expected_columns]
        if not expected:
            return 0.0
        headers_lower = [h.lower().strip() for h in headers]
        matches = sum(1 for e in expected if any(e in h for h in headers_lower))
        return matches / len(expected)

    def normalize_symbol(self, symbol: str) -> str:
        """Normalize stock symbol."""
        if not symbol:
            return ""
        # Remove exchange prefix (NSE:, BSE:)
        symbol = re.sub(r"^(NSE|BSE):", "", symbol.upper())
        # Remove -EQ suffix
        symbol = re.sub(r"-EQ$", "", symbol)
        # Remove whitespace
        symbol = symbol.strip().replace(" ", "")
        return symbol

    def parse_decimal(self, value: str, default: Decimal = Decimal("0")) -> Decimal:
        """Parse decimal value from string."""
        if not value:
            return default
        try:
            # Remove commas, currency symbols, and whitespace
            cleaned = re.sub(r"[,\s\u20b9$]", "", str(value))
            return Decimal(cleaned)
        except (InvalidOperation, ValueError):
            return default

    def parse_date(self, value: str) -> date | None:
        """Parse date from various formats."""
        if not value:
            return None

        # Try various date formats
        formats = [
            "%Y-%m-%d",
            "%d-%m-%Y",
            "%d/%m/%Y",
            "%Y/%m/%d",
            "%d %b %Y",
            "%d-%b-%Y",
            "%b %d, %Y",
        ]

        for fmt in formats:
            try:
                return datetime.strptime(value.strip(), fmt).date()
            except ValueError:
                continue

        return None

    def get_cell(self, row: dict, *keys: str, default: str = "") -> str:
        """Get cell value trying multiple column names."""
        for key in keys:
            # Try exact match
            if key in row:
                return str(row[key]).strip()
            # Try case-insensitive match
            for row_key in row:
                if row_key.lower().strip() == key.lower():
                    return str(row[row_key]).strip()
        return default


class ZerodhaParser(BrokerParser):
    """Parser for Zerodha Console holdings export."""

    @property
    def broker_format(self) -> BrokerFormat:
        return BrokerFormat.ZERODHA

    @property
    def expected_columns(self) -> list[str]:
        return ["Instrument", "Qty.", "Avg. cost", "LTP"]

    def parse_row(self, row: dict, row_number: int) -> ImportedHolding:
        """Parse Zerodha row format."""
        errors = []
        warnings = []

        # Symbol can be in "Instrument" or "Trading Symbol"
        symbol = self.get_cell(row, "Instrument", "Trading Symbol", "Symbol", "tradingsymbol")
        symbol = self.normalize_symbol(symbol)

        if not symbol:
            errors.append("Missing symbol")

        # Quantity
        qty_str = self.get_cell(row, "Qty.", "Qty", "Quantity", "quantity")
        quantity = self.parse_decimal(qty_str)
        if quantity <= 0:
            errors.append(f"Invalid quantity: {qty_str}")

        # Average price
        avg_price_str = self.get_cell(
            row, "Avg. cost", "Avg Cost", "Average Price", "average_price"
        )
        average_price = self.parse_decimal(avg_price_str)
        if average_price <= 0:
            errors.append(f"Invalid average price: {avg_price_str}")

        # Optional: Current price
        ltp_str = self.get_cell(row, "LTP", "Last Price", "Current Price", "last_price")
        current_price = self.parse_decimal(ltp_str) if ltp_str else None

        # Optional: ISIN
        isin = self.get_cell(row, "ISIN", "isin")

        # Exchange
        exchange = "NSE"
        exchange_str = self.get_cell(row, "Exchange", "exchange")
        if exchange_str:
            exchange = "BSE" if "BSE" in exchange_str.upper() else "NSE"

        return ImportedHolding(
            symbol=symbol,
            quantity=quantity,
            average_price=average_price,
            current_price=current_price,
            isin=isin,
            exchange=exchange,
            row_number=row_number,
            status=ImportStatus.INVALID if errors else ImportStatus.VALID,
            errors=errors,
            warnings=warnings,
        )


class GrowwParser(BrokerParser):
    """Parser for Groww holdings export."""

    @property
    def broker_format(self) -> BrokerFormat:
        return BrokerFormat.GROWW

    @property
    def expected_columns(self) -> list[str]:
        return ["Stock Symbol", "Quantity", "Avg Price", "Current Price"]

    def parse_row(self, row: dict, row_number: int) -> ImportedHolding:
        """Parse Groww row format."""
        errors = []
        warnings = []

        # Symbol
        symbol = self.get_cell(row, "Stock Symbol", "Symbol", "Company", "Stock Name", "Scrip Name")
        symbol = self.normalize_symbol(symbol)

        if not symbol:
            errors.append("Missing symbol")

        # Quantity
        qty_str = self.get_cell(row, "Quantity", "Qty", "Units", "Shares")
        quantity = self.parse_decimal(qty_str)
        if quantity <= 0:
            errors.append(f"Invalid quantity: {qty_str}")

        # Average price (Groww uses "Avg Price" or "Buy Average")
        avg_price_str = self.get_cell(
            row, "Avg Price", "Average Price", "Buy Average", "Avg. Cost", "Purchase Price"
        )
        average_price = self.parse_decimal(avg_price_str)
        if average_price <= 0:
            errors.append(f"Invalid average price: {avg_price_str}")

        # Current price
        ltp_str = self.get_cell(row, "Current Price", "LTP", "Market Price")
        current_price = self.parse_decimal(ltp_str) if ltp_str else None

        # ISIN
        isin = self.get_cell(row, "ISIN", "isin")

        # Company name
        name = self.get_cell(row, "Company Name", "Company", "Name")

        return ImportedHolding(
            symbol=symbol,
            quantity=quantity,
            average_price=average_price,
            current_price=current_price,
            isin=isin,
            name=name,
            exchange="NSE",
            row_number=row_number,
            status=ImportStatus.INVALID if errors else ImportStatus.VALID,
            errors=errors,
            warnings=warnings,
        )


class UpstoxParser(BrokerParser):
    """Parser for Upstox holdings export."""

    @property
    def broker_format(self) -> BrokerFormat:
        return BrokerFormat.UPSTOX

    @property
    def expected_columns(self) -> list[str]:
        return ["Trading Symbol", "Quantity", "Average Price", "Last Price"]

    def parse_row(self, row: dict, row_number: int) -> ImportedHolding:
        """Parse Upstox row format."""
        errors = []
        warnings = []

        # Symbol
        symbol = self.get_cell(row, "Trading Symbol", "Symbol", "Instrument")
        symbol = self.normalize_symbol(symbol)

        if not symbol:
            errors.append("Missing symbol")

        # Quantity
        qty_str = self.get_cell(row, "Quantity", "Qty", "Holdings")
        quantity = self.parse_decimal(qty_str)
        if quantity <= 0:
            errors.append(f"Invalid quantity: {qty_str}")

        # Average price
        avg_price_str = self.get_cell(row, "Average Price", "Avg Price", "Buy Avg")
        average_price = self.parse_decimal(avg_price_str)
        if average_price <= 0:
            errors.append(f"Invalid average price: {avg_price_str}")

        # Current price
        ltp_str = self.get_cell(row, "Last Price", "LTP", "Current Price")
        current_price = self.parse_decimal(ltp_str) if ltp_str else None

        # ISIN
        isin = self.get_cell(row, "ISIN", "isin")

        # Exchange
        exchange = "NSE"
        exchange_str = self.get_cell(row, "Exchange", "Segment")
        if exchange_str:
            exchange = "BSE" if "BSE" in exchange_str.upper() else "NSE"

        return ImportedHolding(
            symbol=symbol,
            quantity=quantity,
            average_price=average_price,
            current_price=current_price,
            isin=isin,
            exchange=exchange,
            row_number=row_number,
            status=ImportStatus.INVALID if errors else ImportStatus.VALID,
            errors=errors,
            warnings=warnings,
        )


class AngelOneParser(BrokerParser):
    """Parser for Angel One holdings export."""

    @property
    def broker_format(self) -> BrokerFormat:
        return BrokerFormat.ANGEL_ONE

    @property
    def expected_columns(self) -> list[str]:
        return ["Symbol", "Qty", "Avg Price", "CMP"]

    def parse_row(self, row: dict, row_number: int) -> ImportedHolding:
        """Parse Angel One row format."""
        errors = []
        warnings = []

        symbol = self.get_cell(row, "Symbol", "Scrip", "Trading Symbol")
        symbol = self.normalize_symbol(symbol)

        if not symbol:
            errors.append("Missing symbol")

        qty_str = self.get_cell(row, "Qty", "Quantity", "Holdings")
        quantity = self.parse_decimal(qty_str)
        if quantity <= 0:
            errors.append(f"Invalid quantity: {qty_str}")

        avg_price_str = self.get_cell(row, "Avg Price", "Average Price", "Buy Avg")
        average_price = self.parse_decimal(avg_price_str)
        if average_price <= 0:
            errors.append(f"Invalid average price: {avg_price_str}")

        ltp_str = self.get_cell(row, "CMP", "LTP", "Current Price")
        current_price = self.parse_decimal(ltp_str) if ltp_str else None

        isin = self.get_cell(row, "ISIN", "isin")

        return ImportedHolding(
            symbol=symbol,
            quantity=quantity,
            average_price=average_price,
            current_price=current_price,
            isin=isin,
            exchange="NSE",
            row_number=row_number,
            status=ImportStatus.INVALID if errors else ImportStatus.VALID,
            errors=errors,
            warnings=warnings,
        )


class ICICIDirectParser(BrokerParser):
    """Parser for ICICI Direct holdings export."""

    @property
    def broker_format(self) -> BrokerFormat:
        return BrokerFormat.ICICI_DIRECT

    @property
    def expected_columns(self) -> list[str]:
        return ["Stock Name", "Qty", "Avg Buy Price", "Current Price"]

    def parse_row(self, row: dict, row_number: int) -> ImportedHolding:
        """Parse ICICI Direct row format."""
        errors = []
        warnings = []

        symbol = self.get_cell(row, "Stock Code", "Symbol", "NSE Symbol", "Stock Name")
        symbol = self.normalize_symbol(symbol)

        if not symbol:
            errors.append("Missing symbol")

        qty_str = self.get_cell(row, "Qty", "Quantity", "Total Qty")
        quantity = self.parse_decimal(qty_str)
        if quantity <= 0:
            errors.append(f"Invalid quantity: {qty_str}")

        avg_price_str = self.get_cell(row, "Avg Buy Price", "Avg Price", "Purchase Price")
        average_price = self.parse_decimal(avg_price_str)
        if average_price <= 0:
            errors.append(f"Invalid average price: {avg_price_str}")

        ltp_str = self.get_cell(row, "Current Price", "LTP", "Market Price")
        current_price = self.parse_decimal(ltp_str) if ltp_str else None

        name = self.get_cell(row, "Stock Name", "Company Name", "Scrip Name")
        isin = self.get_cell(row, "ISIN", "isin")

        return ImportedHolding(
            symbol=symbol,
            quantity=quantity,
            average_price=average_price,
            current_price=current_price,
            isin=isin,
            name=name,
            exchange="NSE",
            row_number=row_number,
            status=ImportStatus.INVALID if errors else ImportStatus.VALID,
            errors=errors,
            warnings=warnings,
        )


class HDFCSecuritiesParser(BrokerParser):
    """Parser for HDFC Securities holdings export."""

    @property
    def broker_format(self) -> BrokerFormat:
        return BrokerFormat.HDFC_SECURITIES

    @property
    def expected_columns(self) -> list[str]:
        return ["Scrip Name", "Quantity", "Avg Cost", "Current Market Price"]

    def parse_row(self, row: dict, row_number: int) -> ImportedHolding:
        """Parse HDFC Securities row format."""
        errors = []
        warnings = []

        # HDFC uses "Scrip Code" or "Symbol" for stock identifier
        symbol = self.get_cell(
            row, "Scrip Code", "Symbol", "NSE Symbol", "BSE Symbol", "Trading Symbol", "Scrip Name"
        )
        symbol = self.normalize_symbol(symbol)

        if not symbol:
            errors.append("Missing symbol")

        # Quantity - HDFC uses "Quantity" or "Qty" or "Total Qty"
        qty_str = self.get_cell(row, "Quantity", "Qty", "Total Qty", "Holdings Qty")
        quantity = self.parse_decimal(qty_str)
        if quantity <= 0:
            errors.append(f"Invalid quantity: {qty_str}")

        # Average price - HDFC uses "Avg Cost" or "Average Cost" or "Buy Avg Price"
        avg_price_str = self.get_cell(
            row, "Avg Cost", "Average Cost", "Buy Avg Price", "Avg Buy Price", "Purchase Price"
        )
        average_price = self.parse_decimal(avg_price_str)
        if average_price <= 0:
            errors.append(f"Invalid average price: {avg_price_str}")

        # Current price
        ltp_str = self.get_cell(
            row, "Current Market Price", "CMP", "LTP", "Market Price", "Current Price"
        )
        current_price = self.parse_decimal(ltp_str) if ltp_str else None

        # Name
        name = self.get_cell(row, "Scrip Name", "Company Name", "Security Name")

        # ISIN
        isin = self.get_cell(row, "ISIN", "ISIN No", "ISIN Code")

        # Exchange - HDFC exports often have separate NSE/BSE columns
        exchange = "NSE"
        exchange_str = self.get_cell(row, "Exchange", "Segment", "Market")
        if exchange_str and "BSE" in exchange_str.upper():
            exchange = "BSE"

        # Purchase date (if available)
        date_str = self.get_cell(row, "Purchase Date", "Buy Date", "Trade Date")
        purchase_date = self.parse_date(date_str)

        return ImportedHolding(
            symbol=symbol,
            quantity=quantity,
            average_price=average_price,
            current_price=current_price,
            isin=isin,
            name=name,
            exchange=exchange,
            purchase_date=purchase_date,
            row_number=row_number,
            status=ImportStatus.INVALID if errors else ImportStatus.VALID,
            errors=errors,
            warnings=warnings,
        )


class KotakSecuritiesParser(BrokerParser):
    """Parser for Kotak Securities holdings export."""

    @property
    def broker_format(self) -> BrokerFormat:
        return BrokerFormat.KOTAK_SECURITIES

    @property
    def expected_columns(self) -> list[str]:
        return ["Symbol", "Quantity", "Average Price", "LTP"]

    def parse_row(self, row: dict, row_number: int) -> ImportedHolding:
        """Parse Kotak Securities row format."""
        errors = []
        warnings = []

        # Kotak uses "Symbol" or "Script Name" or "Security"
        symbol = self.get_cell(
            row, "Symbol", "Script Name", "Security", "Scrip", "Trading Symbol", "Stock Symbol"
        )
        symbol = self.normalize_symbol(symbol)

        if not symbol:
            errors.append("Missing symbol")

        # Quantity - Kotak uses various column names
        qty_str = self.get_cell(row, "Quantity", "Qty", "Holdings", "Total Quantity", "Net Qty")
        quantity = self.parse_decimal(qty_str)
        if quantity <= 0:
            errors.append(f"Invalid quantity: {qty_str}")

        # Average price
        avg_price_str = self.get_cell(
            row,
            "Average Price",
            "Avg Price",
            "Buy Average",
            "Avg Cost",
            "Purchase Price",
            "Cost Price",
        )
        average_price = self.parse_decimal(avg_price_str)
        if average_price <= 0:
            errors.append(f"Invalid average price: {avg_price_str}")

        # Current price - Kotak uses "LTP" or "Current Price" or "Market Price"
        ltp_str = self.get_cell(
            row, "LTP", "Current Price", "Market Price", "Last Traded Price", "CMP"
        )
        current_price = self.parse_decimal(ltp_str) if ltp_str else None

        # Name
        name = self.get_cell(row, "Script Name", "Security Name", "Company Name", "Name")

        # ISIN
        isin = self.get_cell(row, "ISIN", "ISIN No")

        # Exchange
        exchange = "NSE"
        exchange_str = self.get_cell(row, "Exchange", "Market", "Segment")
        if exchange_str and "BSE" in exchange_str.upper():
            exchange = "BSE"

        # P&L info as warning if significantly negative
        pnl_str = self.get_cell(row, "P&L", "Profit/Loss", "Unrealized P&L")
        if pnl_str:
            pnl = self.parse_decimal(pnl_str)
            if pnl < Decimal("-10000"):
                warnings.append(f"Significant unrealized loss: ₹{pnl:,.2f}")

        return ImportedHolding(
            symbol=symbol,
            quantity=quantity,
            average_price=average_price,
            current_price=current_price,
            isin=isin,
            name=name,
            exchange=exchange,
            row_number=row_number,
            status=ImportStatus.INVALID if errors else ImportStatus.VALID,
            errors=errors,
            warnings=warnings,
        )


class GenericParser(BrokerParser):
    """Generic parser for standard CSV formats."""

    @property
    def broker_format(self) -> BrokerFormat:
        return BrokerFormat.GENERIC

    @property
    def expected_columns(self) -> list[str]:
        return ["symbol", "quantity", "price"]

    def can_parse(self, headers: list[str]) -> bool:
        """Generic parser can always try to parse."""
        return True

    def parse_row(self, row: dict, row_number: int) -> ImportedHolding:
        """Parse using flexible column matching."""
        errors = []
        warnings = []

        # Try various symbol column names
        symbol = self.get_cell(
            row,
            "symbol",
            "Symbol",
            "Stock",
            "Ticker",
            "Scrip",
            "Instrument",
            "Trading Symbol",
            "Stock Symbol",
        )
        symbol = self.normalize_symbol(symbol)

        if not symbol:
            errors.append("Missing symbol - expected 'symbol' or similar column")

        # Try various quantity column names
        qty_str = self.get_cell(
            row, "quantity", "Quantity", "qty", "Qty", "Units", "Shares", "Holdings"
        )
        quantity = self.parse_decimal(qty_str)
        if quantity <= 0:
            errors.append(f"Invalid quantity: {qty_str}")

        # Try various price column names
        avg_price_str = self.get_cell(
            row,
            "average_price",
            "Average Price",
            "avg_price",
            "Avg Price",
            "Buy Price",
            "Purchase Price",
            "price",
            "Price",
            "Cost",
        )
        average_price = self.parse_decimal(avg_price_str)
        if average_price <= 0:
            errors.append(f"Invalid average price: {avg_price_str}")

        # Optional fields
        ltp_str = self.get_cell(row, "current_price", "Current Price", "ltp", "LTP", "Last Price")
        current_price = self.parse_decimal(ltp_str) if ltp_str else None

        isin = self.get_cell(row, "isin", "ISIN")
        name = self.get_cell(row, "name", "Name", "Company", "Company Name")

        exchange = "NSE"
        exchange_str = self.get_cell(row, "exchange", "Exchange")
        if exchange_str and "BSE" in exchange_str.upper():
            exchange = "BSE"

        date_str = self.get_cell(row, "purchase_date", "Purchase Date", "Date", "Buy Date")
        purchase_date = self.parse_date(date_str)

        return ImportedHolding(
            symbol=symbol,
            quantity=quantity,
            average_price=average_price,
            current_price=current_price,
            isin=isin,
            name=name,
            exchange=exchange,
            purchase_date=purchase_date,
            row_number=row_number,
            status=ImportStatus.INVALID if errors else ImportStatus.VALID,
            errors=errors,
            warnings=warnings,
        )


class ImportService:
    """
    Service for importing portfolio holdings from various sources.

    Features:
    - Auto-detection of broker format
    - Validation and error reporting
    - Duplicate detection
    - Support for CSV and Excel formats
    """

    def __init__(self):
        """Initialize with all available parsers."""
        self.parsers: list[BrokerParser] = [
            ZerodhaParser(),
            GrowwParser(),
            UpstoxParser(),
            AngelOneParser(),
            ICICIDirectParser(),
            HDFCSecuritiesParser(),
            KotakSecuritiesParser(),
            GenericParser(),  # Fallback parser
        ]

    def detect_broker_format(self, headers: list[str]) -> BrokerFormat:
        """
        Auto-detect broker format from CSV headers.

        Args:
            headers: List of column headers

        Returns:
            Detected BrokerFormat
        """
        best_parser = None
        best_score = 0.0
        for parser in self.parsers[:-1]:  # Exclude generic parser
            score = parser.match_score(headers)
            if score > best_score:
                best_parser, best_score = parser, score

        # Several broker layouts use entirely generic column names (Kotak
        # expects Symbol/Quantity/Average Price/LTP), so a partial match used to
        # claim an ordinary CSV and then silently drop the columns that layout
        # does not know - including purchase dates, which decides STCG vs LTCG.
        # Claim a broker format only on a complete match; everything else goes
        # to the generic parser, which reads flexible aliases.
        if best_parser is not None and best_score >= 1.0:
            logger.info(
                "broker_format_detected",
                format=best_parser.broker_format.value,
                headers=headers[:5],
            )
            return best_parser.broker_format

        logger.info("broker_format_generic", best_score=round(best_score, 2), headers=headers[:5])
        return BrokerFormat.GENERIC

    def get_parser(self, broker_format: BrokerFormat) -> BrokerParser:
        """Get parser for specified broker format."""
        for parser in self.parsers:
            if parser.broker_format == broker_format:
                return parser
        return self.parsers[-1]  # Return generic parser as fallback

    def parse_csv(
        self,
        content: str,
        broker_format: BrokerFormat = BrokerFormat.AUTO_DETECT,
        existing_symbols: set[str] | None = None,
    ) -> ImportResult:
        """
        Parse CSV content into holdings.

        Args:
            content: CSV file content as string
            broker_format: Broker format (or AUTO_DETECT)
            existing_symbols: Set of existing symbols for duplicate detection

        Returns:
            ImportResult with parsed holdings
        """
        existing_symbols = existing_symbols or set()
        result = ImportResult(broker_format=broker_format)

        try:
            # Read CSV
            reader = csv.DictReader(io.StringIO(content))
            headers = reader.fieldnames or []

            if not headers:
                result.errors.append("CSV file has no headers")
                return result

            # Auto-detect format if needed
            if broker_format == BrokerFormat.AUTO_DETECT:
                broker_format = self.detect_broker_format(headers)
                result.broker_format = broker_format

            parser = self.get_parser(broker_format)

            # Parse rows
            for row_number, row in enumerate(reader, start=2):  # Start at 2 (1 is header)
                result.total_rows += 1

                try:
                    holding = parser.parse_row(row, row_number)

                    # Check for duplicates
                    if holding.symbol.upper() in existing_symbols:
                        holding.status = ImportStatus.DUPLICATE
                        holding.warnings.append(
                            f"Holding for {holding.symbol} already exists in portfolio"
                        )
                        result.duplicate_count += 1
                    elif holding.status == ImportStatus.VALID:
                        result.valid_count += 1
                        existing_symbols.add(holding.symbol.upper())
                    elif holding.status == ImportStatus.INVALID:
                        result.invalid_count += 1

                    if holding.warnings:
                        result.warning_count += 1
                        if holding.status == ImportStatus.VALID:
                            holding.status = ImportStatus.WARNING

                    result.holdings.append(holding)

                except Exception as e:
                    logger.warning(
                        "row_parse_error",
                        row_number=row_number,
                        error=str(e),
                    )
                    result.errors.append(f"Row {row_number}: {str(e)}")
                    result.invalid_count += 1

        except csv.Error as e:
            result.errors.append(f"CSV parsing error: {str(e)}")
        except Exception as e:
            logger.error("import_parse_error", error=str(e))
            result.errors.append(f"Unexpected error: {str(e)}")

        logger.info(
            "import_parsing_complete",
            broker_format=result.broker_format.value,
            total=result.total_rows,
            valid=result.valid_count,
            duplicates=result.duplicate_count,
            invalid=result.invalid_count,
        )

        return result

    def parse_excel(
        self,
        content: bytes,
        broker_format: BrokerFormat = BrokerFormat.AUTO_DETECT,
        existing_symbols: set[str] | None = None,
        sheet_name: str | None = None,
    ) -> ImportResult:
        """
        Parse Excel content into holdings.

        Args:
            content: Excel file content as bytes
            broker_format: Broker format (or AUTO_DETECT)
            existing_symbols: Set of existing symbols for duplicate detection
            sheet_name: Specific sheet to parse (default: first sheet)

        Returns:
            ImportResult with parsed holdings
        """
        try:
            import openpyxl

            workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True)

            # Select sheet
            if sheet_name:
                if sheet_name not in workbook.sheetnames:
                    result = ImportResult(broker_format=broker_format)
                    result.errors.append(f"Sheet '{sheet_name}' not found")
                    return result
                sheet = workbook[sheet_name]
            else:
                sheet = workbook.active

            # Convert to CSV-like format
            rows = list(sheet.iter_rows(values_only=True))
            if not rows:
                result = ImportResult(broker_format=broker_format)
                result.errors.append("Excel file is empty")
                return result

            # Build CSV string
            csv_buffer = io.StringIO()
            writer = csv.writer(csv_buffer)
            for row in rows:
                writer.writerow([str(cell) if cell is not None else "" for cell in row])

            csv_content = csv_buffer.getvalue()
            return self.parse_csv(csv_content, broker_format, existing_symbols)

        except ImportError:
            result = ImportResult(broker_format=broker_format)
            result.errors.append("openpyxl library required for Excel import")
            return result
        except Exception as e:
            logger.error("excel_parse_error", error=str(e))
            result = ImportResult(broker_format=broker_format)
            result.errors.append(f"Excel parsing error: {str(e)}")
            return result

    def validate_for_import(
        self,
        holdings: list[ImportedHolding],
    ) -> tuple[list[ImportedHolding], list[str]]:
        """
        Validate holdings before final import.

        Args:
            holdings: List of parsed holdings

        Returns:
            Tuple of (valid_holdings, errors)
        """
        valid_holdings = []
        errors = []

        for holding in holdings:
            if holding.status in [ImportStatus.VALID, ImportStatus.WARNING]:
                # Additional validation
                if not holding.symbol:
                    errors.append(f"Row {holding.row_number}: Missing symbol")
                    continue
                if holding.quantity <= 0:
                    errors.append(f"Row {holding.row_number}: Invalid quantity")
                    continue
                if holding.average_price <= 0:
                    errors.append(f"Row {holding.row_number}: Invalid price")
                    continue

                valid_holdings.append(holding)

        return valid_holdings, errors


# Singleton instance
import_service = ImportService()
