"""
Portfolio Import Routes.

Handles file upload, parsing, preview, and import confirmation.
"""

from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

import structlog
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from vriddhi.api.dependencies import get_db
from vriddhi.api.routes.auth import get_current_user
from vriddhi.api.schemas.import_schemas import (
    BrokerFormat,
    ImportConfirmRequest,
    ImportConfirmResponse,
    ImportedHoldingResult,
    ImportPreviewResponse,
    SupportedFormatsResponse,
)
from vriddhi.data.models import Holding, Portfolio, Security, TaxLot
from vriddhi.services.import_service import ImportStatus, import_service

logger = structlog.get_logger(__name__)
router = APIRouter()

# Maximum file size: 10MB
MAX_FILE_SIZE = 10 * 1024 * 1024

# Allowed file extensions
ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}


def validate_file(file: UploadFile) -> None:
    """Validate uploaded file."""
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No filename provided",
        )

    # Check extension
    ext = "." + file.filename.split(".")[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type: {ext}. Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
        )


@router.get("/formats", response_model=SupportedFormatsResponse)
async def get_supported_formats(
    current_user: dict = Depends(get_current_user),
):
    """
    Get list of supported import formats.

    Returns information about each broker format including
    expected columns and file types.
    """
    return SupportedFormatsResponse()


@router.post("/{portfolio_id}/preview", response_model=ImportPreviewResponse)
async def preview_import(
    portfolio_id: str,
    file: UploadFile = File(..., description="CSV or Excel file to import"),
    broker_format: BrokerFormat = Query(
        default=BrokerFormat.AUTO_DETECT, description="Broker format (or auto_detect)"
    ),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Preview import file before confirmation.

    Parses the uploaded file and returns a preview of the holdings
    that will be imported, including validation status for each row.

    This endpoint does NOT modify the database - it only parses and validates.
    Use the confirm endpoint to actually import the holdings.
    """
    validate_file(file)

    # Read file content
    content = await file.read()

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large. Maximum size: {MAX_FILE_SIZE // (1024*1024)}MB",
        )

    # Verify portfolio exists and user owns it
    portfolio_uuid = UUID(portfolio_id)
    result = await db.execute(select(Portfolio).where(Portfolio.id == portfolio_uuid))
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    if str(portfolio.user_id) != current_user["user_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this portfolio",
        )

    logger.info(
        "import_preview_requested",
        portfolio_id=portfolio_id,
        filename=file.filename,
        size=len(content),
        broker_format=broker_format.value,
        user_id=current_user["user_id"],
    )

    # Get existing symbols from database for duplicate detection
    holdings_result = await db.execute(
        select(Security.symbol)
        .join(Holding, Holding.security_id == Security.id)
        .where(Holding.portfolio_id == portfolio_uuid)
    )
    existing_symbols: set[str] = {row[0] for row in holdings_result.fetchall()}

    # Determine file type and parse
    ext = "." + file.filename.split(".")[-1].lower() if "." in file.filename else ""

    try:
        if ext == ".csv":
            # Decode CSV content
            try:
                content_str = content.decode("utf-8")
            except UnicodeDecodeError:
                # Try other encodings
                try:
                    content_str = content.decode("latin-1")
                except UnicodeDecodeError:
                    content_str = content.decode("cp1252")

            result = import_service.parse_csv(
                content_str,
                broker_format=broker_format,
                existing_symbols=existing_symbols,
            )
        elif ext in [".xlsx", ".xls"]:
            result = import_service.parse_excel(
                content,
                broker_format=broker_format,
                existing_symbols=existing_symbols,
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file type: {ext}",
            )

        # Convert to response model
        return ImportPreviewResponse(
            broker_format=BrokerFormat(result.broker_format.value),
            total_rows=result.total_rows,
            valid_count=result.valid_count,
            duplicate_count=result.duplicate_count,
            invalid_count=result.invalid_count,
            warning_count=result.warning_count,
            has_errors=result.has_errors,
            has_warnings=result.has_warnings,
            errors=result.errors,
            holdings=[
                {
                    "symbol": h.symbol,
                    "quantity": str(h.quantity),
                    "average_price": str(h.average_price),
                    "isin": h.isin,
                    "exchange": h.exchange,
                    "name": h.name,
                    "purchase_date": h.purchase_date,
                    "current_price": str(h.current_price) if h.current_price else None,
                    "row_number": h.row_number,
                    "status": ImportStatus(h.status.value).value,
                    "errors": h.errors,
                    "warnings": h.warnings,
                    "hash_key": h.hash_key,
                }
                for h in result.holdings
            ],
        )

    except Exception as e:
        logger.error(
            "import_preview_failed",
            error=str(e),
            portfolio_id=portfolio_id,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse file: {str(e)}",
        )


@router.post("/{portfolio_id}/confirm", response_model=ImportConfirmResponse)
async def confirm_import(
    portfolio_id: str,
    request: ImportConfirmRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Confirm and execute the import.

    Takes the validated holdings from preview and creates
    holdings and tax lots in the database.
    """
    logger.info(
        "import_confirm_requested",
        portfolio_id=portfolio_id,
        holdings_count=len(request.holdings),
        replace_existing=request.replace_existing,
        user_id=current_user["user_id"],
    )

    # Verify portfolio ownership
    portfolio_uuid = UUID(portfolio_id)
    result = await db.execute(select(Portfolio).where(Portfolio.id == portfolio_uuid))
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    if str(portfolio.user_id) != current_user["user_id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this portfolio",
        )

    results: list[ImportedHoldingResult] = []
    total_imported = 0
    total_updated = 0
    total_skipped = 0
    total_errors = 0
    errors: list[str] = []

    for holding in request.holdings:
        try:
            # Find or create security by symbol/ISIN
            security = None
            if holding.isin:
                sec_result = await db.execute(select(Security).where(Security.isin == holding.isin))
                security = sec_result.scalar_one_or_none()

            if not security:
                sec_result = await db.execute(
                    select(Security).where(Security.symbol == holding.symbol)
                )
                security = sec_result.scalar_one_or_none()

            if not security and not holding.isin:
                # A row with no ISIN and no matching security is almost always a
                # typo. Inventing a security for it pollutes the instrument
                # master and shows the user a holding worth ₹0 forever.
                results.append(
                    ImportedHoldingResult(
                        symbol=holding.symbol,
                        status="error",
                        message=f"Unknown symbol '{holding.symbol}'. Check the spelling, or "
                        "include an ISIN column for instruments not yet tracked.",
                    )
                )
                total_errors += 1
                continue

            if not security:
                # Identified by ISIN, so it is a real instrument we do not track
                # yet (a new listing or a mutual fund).
                from vriddhi.data.models import Exchange as ExchangeEnum
                from vriddhi.data.models import SecurityType

                security = Security(
                    id=uuid4(),
                    symbol=holding.symbol,
                    isin=holding.isin,
                    name=holding.name or holding.symbol,
                    security_type=SecurityType.EQUITY,
                    exchange=(
                        ExchangeEnum.NSE
                        if holding.exchange == "NSE"
                        else ExchangeEnum.BSE if holding.exchange == "BSE" else None
                    ),
                )
                db.add(security)
                await db.flush()

            # Check if holding already exists for this portfolio/security
            existing_result = await db.execute(
                select(Holding).where(
                    and_(
                        Holding.portfolio_id == portfolio_uuid,
                        Holding.security_id == security.id,
                    )
                )
            )
            existing_holding = existing_result.scalar_one_or_none()

            holding_id = None
            tax_lot_id = None
            status_text = "created"

            if existing_holding:
                if request.replace_existing:
                    # Update existing holding
                    existing_holding.quantity = holding.quantity
                    existing_holding.average_cost = holding.average_price
                    existing_holding.total_cost_basis = holding.quantity * holding.average_price
                    holding_id = str(existing_holding.id)
                    status_text = "updated"
                    total_updated += 1
                else:
                    # Skip duplicate
                    results.append(
                        ImportedHoldingResult(
                            symbol=holding.symbol,
                            status="skipped",
                            message="Holding already exists. Use replace_existing=true to update.",
                        )
                    )
                    total_skipped += 1
                    continue
            else:
                # Create new holding
                new_holding = Holding(
                    id=uuid4(),
                    portfolio_id=portfolio_uuid,
                    security_id=security.id,
                    quantity=holding.quantity,
                    average_cost=holding.average_price,
                    total_cost_basis=holding.quantity * holding.average_price,
                )
                db.add(new_holding)
                await db.flush()
                holding_id = str(new_holding.id)
                total_imported += 1

            # Create tax lot if requested
            if request.create_tax_lots:
                purchase_dt = holding.purchase_date or date.today()
                new_tax_lot = TaxLot(
                    id=uuid4(),
                    portfolio_id=portfolio_uuid,
                    security_id=security.id,
                    purchase_date=purchase_dt,
                    purchase_price=holding.average_price,
                    quantity=holding.quantity,
                    remaining_quantity=holding.quantity,
                    cost_basis=holding.quantity * holding.average_price,
                    cost_per_unit=holding.average_price,
                )
                db.add(new_tax_lot)
                await db.flush()
                tax_lot_id = str(new_tax_lot.id)

            results.append(
                ImportedHoldingResult(
                    symbol=holding.symbol,
                    status=status_text,
                    holding_id=holding_id,
                    tax_lot_id=tax_lot_id,
                    message=f"Successfully imported {holding.quantity} shares at {holding.average_price}",
                )
            )

            logger.debug(
                "holding_imported",
                symbol=holding.symbol,
                quantity=str(holding.quantity),
                price=str(holding.average_price),
                holding_id=holding_id,
            )

        except Exception as e:
            logger.error(
                "holding_import_failed",
                symbol=holding.symbol,
                error=str(e),
            )
            results.append(
                ImportedHoldingResult(
                    symbol=holding.symbol,
                    status="error",
                    message=str(e),
                )
            )
            total_errors += 1
            errors.append(f"{holding.symbol}: {str(e)}")

    logger.info(
        "import_complete",
        portfolio_id=portfolio_id,
        imported=total_imported,
        updated=total_updated,
        skipped=total_skipped,
        errors=total_errors,
    )

    return ImportConfirmResponse(
        portfolio_id=portfolio_id,
        total_imported=total_imported,
        total_updated=total_updated,
        total_skipped=total_skipped,
        total_errors=total_errors,
        results=results,
        errors=errors,
    )


@router.post("/{portfolio_id}/quick-import")
async def quick_import(
    portfolio_id: str,
    file: UploadFile = File(..., description="CSV or Excel file to import"),
    broker_format: BrokerFormat = Query(
        default=BrokerFormat.AUTO_DETECT, description="Broker format (or auto_detect)"
    ),
    replace_existing: bool = Query(default=False, description="Replace existing holdings"),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Quick import - parse and import in one step.

    Combines preview and confirm steps. Only imports valid rows,
    skipping duplicates and invalid entries.

    Use this for automated imports where manual review is not needed.
    """
    # First, get preview
    preview = await preview_import(portfolio_id, file, broker_format, current_user, db)

    if preview.has_errors and preview.valid_count == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No valid holdings to import. Errors: {preview.errors}",
        )

    # Filter to only valid holdings
    valid_holdings = [h for h in preview.holdings if h.status in ["valid", "warning"]]

    if not valid_holdings:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No valid holdings found in file",
        )

    # Build confirm request
    confirm_request = ImportConfirmRequest(
        holdings=[
            {
                "symbol": h.symbol,
                "quantity": Decimal(h.quantity),
                "average_price": Decimal(h.average_price),
                "isin": h.isin,
                "exchange": h.exchange,
                "name": h.name,
                "purchase_date": h.purchase_date,
                "hash_key": h.hash_key,
            }
            for h in valid_holdings
        ],
        replace_existing=replace_existing,
        create_tax_lots=True,
    )

    # Execute import
    return await confirm_import(portfolio_id, confirm_request, current_user, db)


@router.get("/template")
async def get_import_template(
    broker_format: BrokerFormat = Query(
        default=BrokerFormat.GENERIC, description="Broker format for template"
    ),
    current_user: dict = Depends(get_current_user),
):
    """
    Get a sample CSV template for the specified broker format.

    Returns CSV content that can be used as a template for imports.
    """
    templates = {
        BrokerFormat.ZERODHA: "Instrument,Qty.,Avg. cost,LTP,P&L,Day chg.\nRELIANCE,10,2400.00,2500.00,1000.00,50.00\nTCS,5,3200.00,3300.00,500.00,25.00\n",
        BrokerFormat.GROWW: "Stock Symbol,Company Name,ISIN,Quantity,Avg Price,Current Price,P&L\nRELIANCE,Reliance Industries,INE002A01018,10,2400.00,2500.00,1000.00\nTCS,TCS Ltd,INE467B01029,5,3200.00,3300.00,500.00\n",
        BrokerFormat.UPSTOX: "Trading Symbol,Exchange,Quantity,Average Price,Last Price,P&L\nRELIANCE,NSE,10,2400.00,2500.00,1000.00\nTCS,NSE,5,3200.00,3300.00,500.00\n",
        BrokerFormat.GENERIC: "symbol,quantity,average_price,current_price,exchange,isin,name,purchase_date\nRELIANCE,10,2400.00,2500.00,NSE,INE002A01018,Reliance Industries,2024-01-15\nTCS,5,3200.00,3300.00,NSE,INE467B01029,TCS Ltd,2024-02-20\n",
    }

    template = templates.get(broker_format, templates[BrokerFormat.GENERIC])

    return JSONResponse(
        content={
            "broker_format": broker_format.value,
            "content": template,
            "filename": f"import_template_{broker_format.value}.csv",
        },
        headers={
            "Content-Disposition": f"attachment; filename=import_template_{broker_format.value}.csv",
        },
    )
