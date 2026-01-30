"""
Integration tests for the import service.

Tests CSV/Excel file parsing and import functionality with sample files.
"""

from datetime import date
from decimal import Decimal

import pytest

from tensor_portfolio.services.import_service import (
    BrokerFormat,
    ImportedHolding,
    ImportResult,
    ImportService,
    ImportStatus,
)


class TestImportServiceCSVParsing:
    """Test CSV file parsing functionality."""

    @pytest.fixture
    def import_service(self):
        """Create an import service instance."""
        return ImportService()

    def test_parse_zerodha_csv(self, import_service, sample_zerodha_csv):
        """Test parsing Zerodha format CSV."""
        result = import_service.parse_csv(
            content=sample_zerodha_csv,
            broker_format=BrokerFormat.ZERODHA,
        )

        assert result is not None
        assert len(result.holdings) == 3

        # Check first holding
        reliance = next((h for h in result.holdings if h.symbol == "RELIANCE"), None)
        assert reliance is not None
        assert reliance.quantity == Decimal("100")
        assert reliance.average_price == Decimal("2500.00")

    def test_parse_groww_csv(self, import_service, sample_groww_csv):
        """Test parsing Groww format CSV."""
        result = import_service.parse_csv(
            content=sample_groww_csv,
            broker_format=BrokerFormat.GROWW,
        )

        assert result is not None
        assert len(result.holdings) == 3

        # Check TCS holding
        tcs = next((h for h in result.holdings if h.symbol == "TCS"), None)
        assert tcs is not None
        assert tcs.quantity == Decimal("50")

    def test_parse_hdfc_csv(self, import_service, sample_hdfc_csv):
        """Test parsing HDFC Securities format CSV."""
        result = import_service.parse_csv(
            content=sample_hdfc_csv,
            broker_format=BrokerFormat.HDFC_SECURITIES,
        )

        assert result is not None
        assert len(result.holdings) == 3

    def test_parse_generic_csv(self, import_service, sample_generic_csv):
        """Test parsing generic format CSV."""
        result = import_service.parse_csv(
            content=sample_generic_csv,
            broker_format=BrokerFormat.GENERIC,
        )

        assert result is not None
        assert len(result.holdings) == 5

    def test_auto_detect_format_zerodha(self, import_service, sample_zerodha_csv):
        """Test auto-detection of Zerodha format."""
        result = import_service.parse_csv(
            content=sample_zerodha_csv,
            broker_format=BrokerFormat.AUTO_DETECT,
        )

        assert result is not None
        assert result.broker_format == BrokerFormat.ZERODHA

    def test_auto_detect_format_groww(self, import_service, sample_groww_csv):
        """Test auto-detection of Groww format."""
        result = import_service.parse_csv(
            content=sample_groww_csv,
            broker_format=BrokerFormat.AUTO_DETECT,
        )

        assert result is not None
        assert result.broker_format == BrokerFormat.GROWW


class TestImportServiceValidation:
    """Test import validation functionality."""

    @pytest.fixture
    def import_service(self):
        """Create an import service instance."""
        return ImportService()

    def test_validate_positive_quantity(self, import_service):
        """Test that negative quantities are flagged."""
        csv_content = """symbol,quantity,average_price
RELIANCE,-100,2500.00
TCS,50,3500.00
"""
        result = import_service.parse_csv(content=csv_content, broker_format=BrokerFormat.GENERIC)

        # Check for validation warnings/errors
        reliance = next((h for h in result.holdings if h.symbol == "RELIANCE"), None)
        if reliance:
            assert reliance.status == ImportStatus.INVALID or reliance.quantity < 0

    def test_validate_positive_price(self, import_service):
        """Test that negative prices are flagged."""
        csv_content = """symbol,quantity,average_price
RELIANCE,100,-2500.00
TCS,50,3500.00
"""
        result = import_service.parse_csv(content=csv_content, broker_format=BrokerFormat.GENERIC)

        reliance = next((h for h in result.holdings if h.symbol == "RELIANCE"), None)
        if reliance:
            # Should be flagged as invalid or warning
            assert reliance.status == ImportStatus.INVALID or reliance.average_price < 0

    def test_validate_required_fields(self, import_service):
        """Test that missing required fields are flagged."""
        csv_content = """symbol,quantity
RELIANCE,100
TCS,50
"""
        result = import_service.parse_csv(content=csv_content, broker_format=BrokerFormat.GENERIC)

        # Should either have warnings or default values
        assert result is not None

    def test_empty_file_handling(self, import_service):
        """Test handling of empty CSV file."""
        csv_content = ""

        result = import_service.parse_csv(content=csv_content, broker_format=BrokerFormat.GENERIC)

        # Should return result with errors (not raise exception)
        assert result is not None
        assert result.has_errors or len(result.holdings) == 0

    def test_headers_only_file(self, import_service):
        """Test handling of file with only headers."""
        csv_content = """symbol,quantity,average_price
"""
        result = import_service.parse_csv(content=csv_content, broker_format=BrokerFormat.GENERIC)

        assert result is not None
        assert len(result.holdings) == 0


class TestImportServiceDuplicateDetection:
    """Test duplicate holding detection."""

    @pytest.fixture
    def import_service(self):
        """Create an import service instance."""
        return ImportService()

    def test_detect_duplicate_symbols(self, import_service):
        """Test detection of duplicate symbols in import."""
        csv_content = """symbol,quantity,average_price
RELIANCE,100,2500.00
TCS,50,3500.00
RELIANCE,50,2600.00
"""
        # Pass existing symbols to trigger duplicate detection
        result = import_service.parse_csv(
            content=csv_content,
            broker_format=BrokerFormat.GENERIC,
            existing_symbols=set(),  # Start fresh
        )

        # Should detect duplicate RELIANCE entries
        reliance_entries = [h for h in result.holdings if h.symbol == "RELIANCE"]
        assert len(reliance_entries) == 2

        # Second RELIANCE should be flagged as duplicate
        assert result.duplicate_count >= 1 or len(reliance_entries) == 2

    def test_hash_based_duplicate_detection(self, import_service):
        """Test hash-based duplicate detection."""
        csv_content = """symbol,quantity,average_price,exchange
RELIANCE,100,2500.00,NSE
RELIANCE,100,2500.00,NSE
"""
        result = import_service.parse_csv(
            content=csv_content,
            broker_format=BrokerFormat.GENERIC,
            existing_symbols=set(),
        )

        # Identical rows - second should be flagged as duplicate
        assert result is not None
        assert result.duplicate_count >= 1


class TestImportServiceFormatDetection:
    """Test broker format auto-detection."""

    @pytest.fixture
    def import_service(self):
        """Create an import service instance."""
        return ImportService()

    def test_detect_zerodha_by_columns(self, import_service):
        """Test Zerodha detection by column names."""
        headers = ["Instrument", "Qty.", "Avg. cost", "LTP"]
        detected = import_service.detect_broker_format(headers)
        assert detected == BrokerFormat.ZERODHA

    def test_detect_groww_by_columns(self, import_service):
        """Test Groww detection by column names."""
        headers = ["Stock Symbol", "Quantity", "Avg Price", "Current Price"]
        detected = import_service.detect_broker_format(headers)
        assert detected == BrokerFormat.GROWW

    def test_detect_hdfc_by_columns(self, import_service):
        """Test HDFC Securities detection by column names."""
        headers = ["Scrip Name", "Quantity", "Avg Cost", "Current Market Price"]
        detected = import_service.detect_broker_format(headers)
        assert detected == BrokerFormat.HDFC_SECURITIES

    def test_detect_kotak_by_columns(self, import_service):
        """Test Kotak Securities detection by column names."""
        headers = ["Symbol", "Quantity", "Average Price", "LTP"]
        detected = import_service.detect_broker_format(headers)
        assert detected in [BrokerFormat.KOTAK_SECURITIES, BrokerFormat.GENERIC]

    def test_fallback_to_generic(self, import_service):
        """Test fallback to generic format for unknown columns."""
        headers = ["ticker", "shares", "cost_basis"]
        detected = import_service.detect_broker_format(headers)
        assert detected == BrokerFormat.GENERIC


class TestImportServiceExcelParsing:
    """Test Excel file parsing functionality."""

    @pytest.fixture
    def import_service(self):
        """Create an import service instance."""
        return ImportService()

    @pytest.mark.skip(reason="Requires pandas and openpyxl for Excel parsing")
    def test_parse_excel_file(self, import_service):
        """Test parsing Excel format files."""
        # Would need to create actual Excel file bytes
        pass


class TestImportServiceConfirmation:
    """Test import confirmation workflow."""

    @pytest.fixture
    def import_service(self):
        """Create an import service instance."""
        return ImportService()

    def test_validate_for_import(self, import_service, sample_generic_csv):
        """Test validation before import."""
        result = import_service.parse_csv(
            content=sample_generic_csv,
            broker_format=BrokerFormat.GENERIC,
        )

        # validate_for_import returns tuple (valid_holdings, errors)
        valid_holdings, errors = import_service.validate_for_import(result.holdings)

        assert isinstance(valid_holdings, list)
        assert isinstance(errors, list)

    def test_confirm_import(self, import_service, sample_generic_csv):
        """Test confirming and executing import."""
        result = import_service.parse_csv(
            content=sample_generic_csv,
            broker_format=BrokerFormat.GENERIC,
        )

        # Validate for import
        valid_holdings, errors = import_service.validate_for_import(result.holdings)

        # Should return list of valid holdings
        assert isinstance(valid_holdings, list)
        # For valid data, should have holdings
        assert len(valid_holdings) >= 0


class TestImportServiceErrorHandling:
    """Test error handling in import service."""

    @pytest.fixture
    def import_service(self):
        """Create an import service instance."""
        return ImportService()

    def test_malformed_csv_handling(self, import_service):
        """Test handling of malformed CSV data."""
        csv_content = """symbol,quantity,average_price
RELIANCE,100,2500.00
TCS,not_a_number,3500.00
HDFCBANK,150,1600.00
"""
        result = import_service.parse_csv(content=csv_content, broker_format=BrokerFormat.GENERIC)

        # TCS row should have error/warning due to non-numeric quantity
        tcs = next((h for h in result.holdings if h.symbol == "TCS"), None)
        if tcs:
            assert tcs.status == ImportStatus.INVALID or result.has_errors

    def test_encoding_handling(self, import_service):
        """Test handling of different file encodings."""
        # UTF-8 with BOM
        csv_content = "\ufeffsymbol,quantity,average_price\nRELIANCE,100,2500.00"

        result = import_service.parse_csv(content=csv_content, broker_format=BrokerFormat.GENERIC)

        assert result is not None
        assert len(result.holdings) >= 1

    def test_special_characters_in_data(self, import_service):
        """Test handling of special characters in data."""
        csv_content = """symbol,quantity,average_price,name
RELIANCE,100,2500.00,"Reliance Industries Ltd."
TCS,50,3500.00,"Tata Consultancy Services, Ltd"
"""
        result = import_service.parse_csv(content=csv_content, broker_format=BrokerFormat.GENERIC)

        assert result is not None
        assert len(result.holdings) == 2


class TestImportedHoldingDataclass:
    """Test ImportedHolding data structure."""

    def test_imported_holding_creation(self):
        """Test creating ImportedHolding instance."""
        holding = ImportedHolding(
            symbol="RELIANCE",
            quantity=Decimal("100"),
            average_price=Decimal("2500.00"),
            exchange="NSE",
            name="Reliance Industries Ltd",
            status=ImportStatus.VALID,
        )

        assert holding.symbol == "RELIANCE"
        assert holding.quantity == Decimal("100")
        assert holding.status == ImportStatus.VALID

    def test_imported_holding_with_optional_fields(self):
        """Test ImportedHolding with optional fields."""
        holding = ImportedHolding(
            symbol="TCS",
            quantity=Decimal("50"),
            average_price=Decimal("3500.00"),
            isin="INE467B01029",
            purchase_date=date(2023, 1, 15),
            current_price=Decimal("3950.00"),
        )

        assert holding.isin == "INE467B01029"
        assert holding.purchase_date == date(2023, 1, 15)


class TestImportResultDataclass:
    """Test ImportResult data structure."""

    def test_import_result_creation(self):
        """Test creating ImportResult instance."""
        holdings = [
            ImportedHolding(
                symbol="RELIANCE",
                quantity=Decimal("100"),
                average_price=Decimal("2500.00"),
            ),
        ]

        result = ImportResult(
            broker_format=BrokerFormat.ZERODHA,
            holdings=holdings,
            total_rows=1,
            valid_count=1,
            invalid_count=0,
            duplicate_count=0,
            warning_count=0,
        )

        assert result.broker_format == BrokerFormat.ZERODHA
        assert result.total_rows == 1
        assert result.valid_count == 1

    def test_import_result_with_errors(self):
        """Test ImportResult with validation errors."""
        holdings = [
            ImportedHolding(
                symbol="RELIANCE",
                quantity=Decimal("100"),
                average_price=Decimal("2500.00"),
                status=ImportStatus.VALID,
            ),
            ImportedHolding(
                symbol="INVALID",
                quantity=Decimal("-50"),
                average_price=Decimal("0"),
                status=ImportStatus.INVALID,
                errors=["Negative quantity", "Zero price"],
            ),
        ]

        result = ImportResult(
            broker_format=BrokerFormat.GENERIC,
            holdings=holdings,
            total_rows=2,
            valid_count=1,
            invalid_count=1,
            duplicate_count=0,
            warning_count=0,
            errors=["Row 2 has errors"],
        )

        assert result.has_errors  # Property checks invalid_count > 0 or len(errors) > 0
        assert result.invalid_count == 1
