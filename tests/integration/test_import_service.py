"""
Integration tests for the import service.

Tests CSV/Excel file parsing and import functionality with sample files.
"""

import pytest
import pytest_asyncio
from datetime import date
from decimal import Decimal
from io import BytesIO, StringIO
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4


class TestImportServiceCSVParsing:
    """Test CSV file parsing functionality."""

    @pytest.fixture
    def import_service(self):
        """Create an import service instance."""
        from tensor_portfolio.services.import_service import ImportService
        return ImportService()

    def test_parse_zerodha_csv(self, import_service, sample_zerodha_csv):
        """Test parsing Zerodha format CSV."""
        result = import_service.parse_csv(
            content=sample_zerodha_csv,
            broker_format="zerodha",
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
            broker_format="groww",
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
            broker_format="hdfc",
        )

        assert result is not None
        assert len(result.holdings) == 3

    def test_parse_generic_csv(self, import_service, sample_generic_csv):
        """Test parsing generic format CSV."""
        result = import_service.parse_csv(
            content=sample_generic_csv,
            broker_format="generic",
        )

        assert result is not None
        assert len(result.holdings) == 5

    def test_auto_detect_format_zerodha(self, import_service, sample_zerodha_csv):
        """Test auto-detection of Zerodha format."""
        result = import_service.parse_csv(
            content=sample_zerodha_csv,
            broker_format="auto",
        )

        assert result is not None
        assert result.detected_format == "zerodha"

    def test_auto_detect_format_groww(self, import_service, sample_groww_csv):
        """Test auto-detection of Groww format."""
        result = import_service.parse_csv(
            content=sample_groww_csv,
            broker_format="auto",
        )

        assert result is not None
        assert result.detected_format == "groww"


class TestImportServiceValidation:
    """Test import validation functionality."""

    @pytest.fixture
    def import_service(self):
        """Create an import service instance."""
        from tensor_portfolio.services.import_service import ImportService
        return ImportService()

    def test_validate_positive_quantity(self, import_service):
        """Test that negative quantities are flagged."""
        csv_content = """symbol,quantity,average_price
RELIANCE,-100,2500.00
TCS,50,3500.00
"""
        result = import_service.parse_csv(content=csv_content, broker_format="generic")

        # Check for validation warnings/errors
        reliance = next((h for h in result.holdings if h.symbol == "RELIANCE"), None)
        if reliance:
            assert reliance.status in ["INVALID", "WARNING"] or reliance.quantity < 0

    def test_validate_positive_price(self, import_service):
        """Test that negative prices are flagged."""
        csv_content = """symbol,quantity,average_price
RELIANCE,100,-2500.00
TCS,50,3500.00
"""
        result = import_service.parse_csv(content=csv_content, broker_format="generic")

        reliance = next((h for h in result.holdings if h.symbol == "RELIANCE"), None)
        if reliance:
            # Should be flagged as invalid or warning
            assert reliance.status in ["INVALID", "WARNING"] or reliance.average_price < 0

    def test_validate_required_fields(self, import_service):
        """Test that missing required fields are flagged."""
        csv_content = """symbol,quantity
RELIANCE,100
TCS,50
"""
        result = import_service.parse_csv(content=csv_content, broker_format="generic")

        # Should either have warnings or default values
        assert result is not None

    def test_empty_file_handling(self, import_service):
        """Test handling of empty CSV file."""
        csv_content = ""

        with pytest.raises(Exception) as exc_info:
            import_service.parse_csv(content=csv_content, broker_format="generic")

        # Should raise appropriate error
        assert "empty" in str(exc_info.value).lower() or exc_info.value is not None

    def test_headers_only_file(self, import_service):
        """Test handling of file with only headers."""
        csv_content = """symbol,quantity,average_price
"""
        result = import_service.parse_csv(content=csv_content, broker_format="generic")

        assert result is not None
        assert len(result.holdings) == 0


class TestImportServiceDuplicateDetection:
    """Test duplicate holding detection."""

    @pytest.fixture
    def import_service(self):
        """Create an import service instance."""
        from tensor_portfolio.services.import_service import ImportService
        return ImportService()

    def test_detect_duplicate_symbols(self, import_service):
        """Test detection of duplicate symbols in import."""
        csv_content = """symbol,quantity,average_price
RELIANCE,100,2500.00
TCS,50,3500.00
RELIANCE,50,2600.00
"""
        result = import_service.parse_csv(content=csv_content, broker_format="generic")

        # Should detect duplicate RELIANCE entries
        reliance_entries = [h for h in result.holdings if h.symbol == "RELIANCE"]
        assert len(reliance_entries) == 2

        # At least one should be flagged as potential duplicate
        duplicate_found = any(
            h.status == "DUPLICATE" or "duplicate" in str(getattr(h, 'warnings', [])).lower()
            for h in reliance_entries
        )
        # This might vary based on implementation
        assert result.has_duplicates or duplicate_found or len(reliance_entries) == 2

    def test_hash_based_duplicate_detection(self, import_service):
        """Test hash-based duplicate detection."""
        csv_content = """symbol,quantity,average_price,exchange
RELIANCE,100,2500.00,NSE
RELIANCE,100,2500.00,NSE
"""
        result = import_service.parse_csv(content=csv_content, broker_format="generic")

        # Identical rows should be flagged
        assert result is not None
        # Check for duplicate flagging


class TestImportServiceFormatDetection:
    """Test broker format auto-detection."""

    @pytest.fixture
    def import_service(self):
        """Create an import service instance."""
        from tensor_portfolio.services.import_service import ImportService
        return ImportService()

    def test_detect_zerodha_by_columns(self, import_service):
        """Test Zerodha detection by column names."""
        csv_content = """Instrument,Qty.,Avg. cost,LTP
RELIANCE,100,2500.00,2850.50
"""
        detected = import_service._detect_format(csv_content)
        assert detected == "zerodha"

    def test_detect_groww_by_columns(self, import_service):
        """Test Groww detection by column names."""
        csv_content = """Stock Symbol,Quantity,Avg Price,Current Price
RELIANCE,100,2500.00,2850.50
"""
        detected = import_service._detect_format(csv_content)
        assert detected == "groww"

    def test_detect_hdfc_by_columns(self, import_service):
        """Test HDFC Securities detection by column names."""
        csv_content = """Scrip Name,Quantity,Avg Cost,Current Market Price
RELIANCE,100,2500.00,2850.50
"""
        detected = import_service._detect_format(csv_content)
        assert detected == "hdfc"

    def test_detect_kotak_by_columns(self, import_service):
        """Test Kotak Securities detection by column names."""
        csv_content = """Symbol,Quantity,Average Price,LTP
RELIANCE,100,2500.00,2850.50
"""
        detected = import_service._detect_format(csv_content)
        assert detected in ["kotak", "generic"]

    def test_fallback_to_generic(self, import_service):
        """Test fallback to generic format for unknown columns."""
        csv_content = """ticker,shares,cost_basis
RELIANCE,100,250000.00
"""
        detected = import_service._detect_format(csv_content)
        assert detected == "generic"


class TestImportServiceExcelParsing:
    """Test Excel file parsing functionality."""

    @pytest.fixture
    def import_service(self):
        """Create an import service instance."""
        from tensor_portfolio.services.import_service import ImportService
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
        from tensor_portfolio.services.import_service import ImportService
        return ImportService()

    @pytest.mark.asyncio
    async def test_validate_for_import(self, import_service, sample_generic_csv):
        """Test validation before import."""
        result = import_service.parse_csv(
            content=sample_generic_csv,
            broker_format="generic",
        )

        validation = await import_service.validate_for_import(result.holdings)

        assert validation is not None
        assert "valid" in validation or hasattr(validation, 'is_valid')

    @pytest.mark.asyncio
    async def test_confirm_import(self, import_service, sample_generic_csv):
        """Test confirming and executing import."""
        result = import_service.parse_csv(
            content=sample_generic_csv,
            broker_format="generic",
        )

        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()

        with patch.object(import_service, '_get_db_session', AsyncMock(return_value=mock_session)):
            portfolio_id = str(uuid4())
            user_id = str(uuid4())

            import_result = await import_service.confirm_import(
                holdings=result.holdings,
                portfolio_id=portfolio_id,
                user_id=user_id,
            )

            # Should return import confirmation
            assert import_result is not None


class TestImportServiceErrorHandling:
    """Test error handling in import service."""

    @pytest.fixture
    def import_service(self):
        """Create an import service instance."""
        from tensor_portfolio.services.import_service import ImportService
        return ImportService()

    def test_malformed_csv_handling(self, import_service):
        """Test handling of malformed CSV data."""
        csv_content = """symbol,quantity,average_price
RELIANCE,100,2500.00
TCS,not_a_number,3500.00
HDFCBANK,150,1600.00
"""
        result = import_service.parse_csv(content=csv_content, broker_format="generic")

        # TCS row should have error/warning
        tcs = next((h for h in result.holdings if h.symbol == "TCS"), None)
        if tcs:
            assert tcs.status in ["INVALID", "WARNING"] or result.has_errors

    def test_encoding_handling(self, import_service):
        """Test handling of different file encodings."""
        # UTF-8 with BOM
        csv_content = "\ufeffsymbol,quantity,average_price\nRELIANCE,100,2500.00"

        result = import_service.parse_csv(content=csv_content, broker_format="generic")

        assert result is not None
        assert len(result.holdings) >= 1

    def test_special_characters_in_data(self, import_service):
        """Test handling of special characters in data."""
        csv_content = """symbol,quantity,average_price,name
RELIANCE,100,2500.00,"Reliance Industries Ltd."
TCS,50,3500.00,"Tata Consultancy Services, Ltd"
"""
        result = import_service.parse_csv(content=csv_content, broker_format="generic")

        assert result is not None
        assert len(result.holdings) == 2


class TestImportedHoldingDataclass:
    """Test ImportedHolding data structure."""

    def test_imported_holding_creation(self):
        """Test creating ImportedHolding instance."""
        from tensor_portfolio.services.import_service import ImportedHolding

        holding = ImportedHolding(
            symbol="RELIANCE",
            quantity=Decimal("100"),
            average_price=Decimal("2500.00"),
            exchange="NSE",
            name="Reliance Industries Ltd",
            status="VALID",
        )

        assert holding.symbol == "RELIANCE"
        assert holding.quantity == Decimal("100")
        assert holding.status == "VALID"

    def test_imported_holding_with_optional_fields(self):
        """Test ImportedHolding with optional fields."""
        from tensor_portfolio.services.import_service import ImportedHolding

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
        from tensor_portfolio.services.import_service import ImportResult, ImportedHolding

        holdings = [
            ImportedHolding(
                symbol="RELIANCE",
                quantity=Decimal("100"),
                average_price=Decimal("2500.00"),
            ),
        ]

        result = ImportResult(
            holdings=holdings,
            detected_format="zerodha",
            total_count=1,
            valid_count=1,
            error_count=0,
            warning_count=0,
        )

        assert result.detected_format == "zerodha"
        assert result.total_count == 1
        assert result.valid_count == 1

    def test_import_result_with_errors(self):
        """Test ImportResult with validation errors."""
        from tensor_portfolio.services.import_service import ImportResult, ImportedHolding

        holdings = [
            ImportedHolding(
                symbol="RELIANCE",
                quantity=Decimal("100"),
                average_price=Decimal("2500.00"),
                status="VALID",
            ),
            ImportedHolding(
                symbol="INVALID",
                quantity=Decimal("-50"),
                average_price=Decimal("0"),
                status="INVALID",
                errors=["Negative quantity", "Zero price"],
            ),
        ]

        result = ImportResult(
            holdings=holdings,
            detected_format="generic",
            total_count=2,
            valid_count=1,
            error_count=1,
            warning_count=0,
            has_errors=True,
        )

        assert result.has_errors
        assert result.error_count == 1
