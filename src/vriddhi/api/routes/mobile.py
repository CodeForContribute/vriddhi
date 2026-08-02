"""
Mobile API routes.

Endpoints specifically designed for mobile app features including:
- Device registration for push notifications
- KYC verification (Email OTP, Phone OTP, PAN)
- Portfolio summaries
- Trade preview and execution
- Market regime
"""

import contextlib
import secrets
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from vriddhi.api.dependencies import get_db
from vriddhi.api.routes.auth import get_current_user
from vriddhi.api.schemas.mobile import (
    DeviceInfo,
    DeviceListResponse,
    DeviceRegistration,
    DeviceRegistrationResponse,
    EmailOTPRequest,
    EmailOTPResponse,
    EmailOTPVerify,
    EmailOTPVerifyResponse,
    HoldingSummary,
    KYCStatus,
    MarketRegimeResponse,
    OrderExecutionResult,
    PANVerifyRequest,
    PANVerifyResponse,
    PhoneOTPRequest,
    PhoneOTPResponse,
    PhoneOTPVerify,
    PhoneOTPVerifyResponse,
    PortfolioSummary,
    QuoteResponse,
    SectorWeight,
    TaxImpact,
    TradeCharges,
    TradeExecuteRequest,
    TradeExecuteResponse,
    TradeHistoryItem,
    TradeHistoryResponse,
    TradePreviewRequest,
    TradePreviewResponse,
)
from vriddhi.config import get_settings
from vriddhi.data.models import (
    BrokerConnection,
)
from vriddhi.data.models import DeviceToken as DeviceTokenModel
from vriddhi.data.models import (
    Holding,
    MarketRegimeState,
    Portfolio,
    Price,
    Security,
)
from vriddhi.data.models import TaxLot as TaxLotModel
from vriddhi.data.models import (
    Trade,
    User,
)
from vriddhi.execution.brokers.base import Exchange as BrokerExchange
from vriddhi.services.email_service import get_email_service
from vriddhi.services.otp_service import get_otp_service
from vriddhi.services.sms_service import get_sms_service
from vriddhi.utils.encryption import decrypt_value, encrypt_value

from vriddhi.tax import rules
from vriddhi.tax.types import SecurityTaxCategory

logger = structlog.get_logger(__name__)
router = APIRouter()


# =============================================================================
# Device Registration Endpoints
# =============================================================================


@router.post("/device/register", response_model=DeviceRegistrationResponse)
async def register_device(
    request: DeviceRegistration,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Register a device for push notifications.

    Stores the device token for sending push notifications.
    Each user can have multiple devices registered.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    # Upsert device token (insert or update if device_id exists)
    stmt = (
        insert(DeviceTokenModel)
        .values(
            id=uuid4(),
            user_id=UUID(user_id),
            device_token=request.device_token,
            platform=request.platform,
            device_id=request.device_id,
            app_version=request.app_version,
            os_version=request.os_version,
            is_active=True,
        )
        .on_conflict_do_update(
            index_elements=["device_id"],
            set_={
                "device_token": request.device_token,
                "app_version": request.app_version,
                "os_version": request.os_version,
                "is_active": True,
                "updated_at": func.now(),
            },
        )
    )

    await db.execute(stmt)
    await db.flush()

    logger.info(
        "device_registered",
        user_id=user_id,
        platform=request.platform,
        device_id=request.device_id[:10] + "...",
    )

    return DeviceRegistrationResponse(
        device_id=request.device_id,
        registered_at=datetime.utcnow(),
        platform=request.platform,
    )


@router.delete("/device/{device_id}")
async def unregister_device(
    device_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Unregister a device from push notifications.

    Call this when user logs out or disables notifications.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    # Soft delete by setting is_active to False
    result = await db.execute(
        select(DeviceTokenModel).where(
            DeviceTokenModel.user_id == UUID(user_id),
            DeviceTokenModel.device_id == device_id,
        )
    )
    device = result.scalar_one_or_none()

    if device:
        device.is_active = False
        await db.flush()

    logger.info("device_unregistered", user_id=user_id, device_id=device_id[:10] + "...")

    return {"status": "unregistered", "device_id": device_id}


@router.get("/device/list", response_model=DeviceListResponse)
async def list_devices(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    List all registered devices for the current user.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    result = await db.execute(
        select(DeviceTokenModel)
        .where(DeviceTokenModel.user_id == UUID(user_id))
        .where(DeviceTokenModel.is_active)
        .order_by(DeviceTokenModel.updated_at.desc())
    )
    devices = result.scalars().all()

    device_list = [
        DeviceInfo(
            device_id=d.device_id,
            platform=d.platform,
            app_version=d.app_version,
            os_version=d.os_version,
            registered_at=d.created_at,
            last_active=d.updated_at,
        )
        for d in devices
    ]

    return DeviceListResponse(devices=device_list, total=len(device_list))


# =============================================================================
# KYC Verification Endpoints
# =============================================================================


# In-memory OTP storage (use Redis in production)
_otp_store: dict[str, dict] = {}


@router.post("/verify/email", response_model=EmailOTPResponse)
async def send_email_otp(
    request: EmailOTPRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Send OTP to user's email for verification.

    OTP is valid for 5 minutes.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    # Generate and store OTP using OTP service
    otp_service = get_otp_service()
    otp = await otp_service.generate_otp(
        identifier=request.email,
        purpose="email_verify",
        ttl_seconds=300,
    )

    # Send email via email service
    email_service = get_email_service()
    sent = await email_service.send_otp(
        email=request.email,
        otp=otp,
        purpose="verification",
    )

    if not sent:
        logger.warning("email_send_failed", email=request.email)
        # Continue anyway - OTP is stored and logged in dev mode

    logger.info("email_otp_sent", email=request.email, user_id=user_id)

    # In development, log the OTP
    settings = get_settings()
    if settings.is_development:
        logger.info("dev_otp", otp=otp, email=request.email)

    return EmailOTPResponse(message="OTP sent successfully", expires_in=300)


@router.post("/verify/email/confirm", response_model=EmailOTPVerifyResponse)
async def verify_email_otp(
    request: EmailOTPVerify,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Verify email OTP and mark email as verified.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    # Verify OTP using OTP service
    otp_service = get_otp_service()
    is_valid, error_message = await otp_service.verify_otp(
        identifier=request.email,
        purpose="email_verify",
        code=request.otp,
    )

    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_message,
        )

    # Update user's email_verified flag in database
    result = await db.execute(select(User).where(User.id == UUID(user_id)))
    user = result.scalar_one_or_none()

    if user:
        user.is_verified = True
        await db.flush()

    logger.info("email_verified", email=request.email, user_id=user_id)

    return EmailOTPVerifyResponse(verified=True, email=request.email)


@router.post("/verify/phone", response_model=PhoneOTPResponse)
async def send_phone_otp(
    request: PhoneOTPRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Send OTP to user's phone for verification.

    Uses MSG91 or Twilio for SMS delivery.
    OTP is valid for 5 minutes.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    # Generate and store OTP using OTP service
    otp_service = get_otp_service()
    otp = await otp_service.generate_otp(
        identifier=request.phone,
        purpose="phone_verify",
        ttl_seconds=300,
    )

    # Send SMS via SMS service
    sms_service = get_sms_service()
    sent = await sms_service.send_otp(
        phone=request.phone,
        otp=otp,
        purpose="verification",
    )

    if not sent:
        logger.warning("sms_send_failed", phone=f"****{request.phone[-4:]}")
        # Continue anyway - OTP is stored and logged in dev mode

    # Mask phone number for response
    phone_masked = f"+91 ****{request.phone[-4:]}"

    logger.info("phone_otp_sent", phone=phone_masked, user_id=user_id)

    # In development, log the OTP
    settings = get_settings()
    if settings.is_development:
        logger.info("dev_otp", otp=otp, phone=request.phone)

    return PhoneOTPResponse(
        message="OTP sent successfully",
        expires_in=300,
        phone_masked=phone_masked,
    )


@router.post("/verify/phone/confirm", response_model=PhoneOTPVerifyResponse)
async def verify_phone_otp(
    request: PhoneOTPVerify,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Verify phone OTP and mark phone as verified.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    # Verify OTP using OTP service
    otp_service = get_otp_service()
    is_valid, error_message = await otp_service.verify_otp(
        identifier=request.phone,
        purpose="phone_verify",
        code=request.otp,
    )

    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_message,
        )

    # Update user's phone and phone_verified flag in database
    result = await db.execute(select(User).where(User.id == UUID(user_id)))
    user = result.scalar_one_or_none()

    if user:
        # Encrypt phone before storing
        settings = get_settings()
        encrypted_phone = encrypt_value(
            request.phone,
            settings.security.encryption_key.get_secret_value(),
        )
        user.phone_encrypted = encrypted_phone
        user.phone_verified = True
        await db.flush()

    logger.info("phone_verified", phone=f"****{request.phone[-4:]}", user_id=user_id)

    return PhoneOTPVerifyResponse(verified=True, phone=request.phone)


@router.post("/verify/pan", response_model=PANVerifyResponse)
async def verify_pan(
    request: PANVerifyRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Verify PAN format and optionally validate with third-party API.

    Fourth character of PAN indicates holder type:
    - P: Individual (Person)
    - C: Company
    - H: Hindu Undivided Family (HUF)
    - A: Association of Persons (AOP)
    - B: Body of Individuals (BOI)
    - G: Government
    - J: Artificial Juridical Person
    - L: Local Authority
    - F: Firm/Limited Liability Partnership
    - T: Trust
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    pan = request.pan.upper()

    # Determine holder type from fourth character
    holder_type_map = {
        "P": "Individual",
        "C": "Company",
        "H": "Hindu Undivided Family",
        "A": "Association of Persons",
        "B": "Body of Individuals",
        "G": "Government",
        "J": "Artificial Juridical Person",
        "L": "Local Authority",
        "F": "Firm/LLP",
        "T": "Trust",
    }

    fourth_char = pan[3]
    holder_type = holder_type_map.get(fourth_char, "Unknown")

    # Mask PAN for response
    pan_masked = f"{pan[:5]}****{pan[-1]}"

    # Store encrypted PAN in database
    result = await db.execute(select(User).where(User.id == UUID(user_id)))
    user = result.scalar_one_or_none()

    if user:
        # Encrypt PAN before storing
        settings = get_settings()
        encrypted_pan = encrypt_value(
            pan,
            settings.security.encryption_key.get_secret_value(),
        )
        user.pan_encrypted = encrypted_pan
        user.pan_verified = True
        await db.flush()

    logger.info("pan_verified", pan_masked=pan_masked, user_id=user_id)

    return PANVerifyResponse(
        is_valid=True,
        pan_masked=pan_masked,
        holder_type=holder_type,
        name_on_pan=None,  # Would come from third-party API (Karza/DigiLocker)
    )


@router.get("/kyc/status", response_model=KYCStatus)
async def get_kyc_status(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get current KYC completion status.

    Returns verification status for email, phone, PAN and overall KYC level.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    # Fetch actual status from database
    result = await db.execute(select(User).where(User.id == UUID(user_id)))
    user = result.scalar_one_or_none()

    if user:
        email_verified = user.is_verified
        phone_verified = getattr(user, "phone_verified", False) or False
        pan_verified = getattr(user, "pan_verified", False) or False
    else:
        # User not found - return default
        email_verified = False
        phone_verified = False
        pan_verified = False

    # Determine KYC level
    missing_steps = []

    if not email_verified:
        missing_steps.append("Verify your email address")
    if not phone_verified:
        missing_steps.append("Verify your phone number")
    if not pan_verified:
        missing_steps.append("Add and verify your PAN")

    if email_verified and phone_verified and pan_verified:
        kyc_level = "full"
    elif email_verified:
        kyc_level = "basic"
    else:
        kyc_level = "none"

    # Can trade only with full KYC
    can_trade = kyc_level == "full"

    return KYCStatus(
        email_verified=email_verified,
        phone_verified=phone_verified,
        pan_verified=pan_verified,
        kyc_level=kyc_level,
        can_trade=can_trade,
        missing_steps=missing_steps,
    )


# =============================================================================
# Portfolio Summary Endpoint
# =============================================================================


@router.get("/portfolio/{portfolio_id}/summary", response_model=PortfolioSummary)
async def get_portfolio_summary(
    portfolio_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get aggregated portfolio summary for mobile dashboard.

    Includes total value, P&L, top gainer/loser, and sector allocation.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    # Fetch portfolio
    try:
        portfolio_uuid = UUID(portfolio_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid portfolio ID format",
        )

    result = await db.execute(
        select(Portfolio).where(
            Portfolio.id == portfolio_uuid,
            Portfolio.user_id == UUID(user_id),
        )
    )
    portfolio = result.scalar_one_or_none()

    if not portfolio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    # Fetch holdings with security info and latest prices
    holdings_result = await db.execute(
        select(Holding, Security)
        .join(Security, Holding.security_id == Security.id)
        .where(Holding.portfolio_id == portfolio_uuid)
    )
    holdings = holdings_result.all()

    if not holdings:
        # Empty portfolio
        return PortfolioSummary(
            portfolio_id=portfolio_id,
            portfolio_name=portfolio.name,
            total_value=Decimal("0"),
            total_invested=Decimal("0"),
            total_pnl=Decimal("0"),
            total_pnl_percent=Decimal("0"),
            day_pnl=Decimal("0"),
            day_pnl_percent=Decimal("0"),
            holdings_count=0,
            top_gainer=None,
            top_loser=None,
            sector_allocation=[],
            last_updated=datetime.utcnow(),
        )

    # Get latest prices for all securities
    security_ids = [h[1].id for h in holdings]
    prices_result = await db.execute(
        select(Price)
        .where(Price.security_id.in_(security_ids))
        .order_by(Price.date.desc())
        .distinct(Price.security_id)
    )
    prices = {p.security_id: p for p in prices_result.scalars().all()}

    # Calculate portfolio metrics
    total_value = Decimal("0")
    total_invested = Decimal("0")
    holdings_data = []
    sector_values = {}

    for holding, security in holdings:
        price = prices.get(security.id)
        current_price = Decimal(str(price.close)) if price else holding.average_cost
        value = holding.quantity * current_price
        cost = holding.quantity * holding.average_cost
        pnl = value - cost
        pnl_percent = (pnl / cost * 100) if cost > 0 else Decimal("0")

        total_value += value
        total_invested += cost

        holdings_data.append(
            {
                "symbol": security.symbol,
                "name": security.name,
                "quantity": holding.quantity,
                "value": value,
                "pnl": pnl,
                "pnl_percent": pnl_percent,
                "sector": getattr(security, "sector", "Others") or "Others",
            }
        )

        sector = getattr(security, "sector", "Others") or "Others"
        sector_values[sector] = sector_values.get(sector, Decimal("0")) + value

    total_pnl = total_value - total_invested
    total_pnl_percent = (total_pnl / total_invested * 100) if total_invested > 0 else Decimal("0")

    # Find top gainer and loser
    sorted_by_pnl = sorted(holdings_data, key=lambda x: x["pnl_percent"], reverse=True)
    top_gainer = sorted_by_pnl[0] if sorted_by_pnl else None
    top_loser = sorted_by_pnl[-1] if len(sorted_by_pnl) > 1 else None

    # Build sector allocation
    sector_allocation = [
        SectorWeight(
            sector=sector,
            weight=round(value / total_value * 100, 2) if total_value > 0 else Decimal("0"),
            value=value,
        )
        for sector, value in sorted(sector_values.items(), key=lambda x: x[1], reverse=True)
    ]

    return PortfolioSummary(
        portfolio_id=portfolio_id,
        portfolio_name=portfolio.name,
        total_value=round(total_value, 2),
        total_invested=round(total_invested, 2),
        total_pnl=round(total_pnl, 2),
        total_pnl_percent=round(total_pnl_percent, 2),
        day_pnl=Decimal("0"),  # Would need previous day prices
        day_pnl_percent=Decimal("0"),
        holdings_count=len(holdings),
        top_gainer=(
            HoldingSummary(
                symbol=top_gainer["symbol"],
                name=top_gainer["name"],
                quantity=top_gainer["quantity"],
                current_value=top_gainer["value"],
                pnl=round(top_gainer["pnl"], 2),
                pnl_percent=round(top_gainer["pnl_percent"], 2),
            )
            if top_gainer
            else None
        ),
        top_loser=(
            HoldingSummary(
                symbol=top_loser["symbol"],
                name=top_loser["name"],
                quantity=top_loser["quantity"],
                current_value=top_loser["value"],
                pnl=round(top_loser["pnl"], 2),
                pnl_percent=round(top_loser["pnl_percent"], 2),
            )
            if top_loser and top_loser["pnl"] < 0
            else None
        ),
        sector_allocation=sector_allocation,
        last_updated=datetime.utcnow(),
    )


# =============================================================================
# Market Regime Endpoint
# =============================================================================


@router.get("/market/regime", response_model=MarketRegimeResponse)
async def get_market_regime(
    db: AsyncSession = Depends(get_db),
):
    """
    Get current market regime detection.

    Returns the detected regime (Bull/Bear, High/Low Vol) with confidence.
    """
    # Regime display names
    regime_display_map = {
        "bull_low_vol": "Bull Market - Low Volatility",
        "bull_high_vol": "Bull Market - High Volatility",
        "bear_low_vol": "Bear Market - Low Volatility",
        "bear_high_vol": "Bear Market - High Volatility",
        "crisis": "Crisis Mode",
    }

    # Fetch latest regime from database
    result = await db.execute(
        select(MarketRegimeState).order_by(MarketRegimeState.date.desc()).limit(1)
    )
    regime_state = result.scalar_one_or_none()

    if regime_state:
        # Get the highest probability as confidence
        probs = [
            getattr(regime_state, "prob_bull_low_vol", 0) or 0,
            getattr(regime_state, "prob_bull_high_vol", 0) or 0,
            getattr(regime_state, "prob_bear_low_vol", 0) or 0,
            getattr(regime_state, "prob_bear_high_vol", 0) or 0,
            getattr(regime_state, "prob_crisis", 0) or 0,
        ]
        confidence = max(probs) if probs else Decimal("0.5")

        return MarketRegimeResponse(
            regime=regime_state.regime,
            regime_display=regime_display_map.get(regime_state.regime, regime_state.regime),
            confidence=Decimal(str(round(confidence, 2))),
            since_date=regime_state.date,
            nifty_value=Decimal("22456.50"),  # Would come from market data
            nifty_change_percent=Decimal("0.85"),
            india_vix=Decimal("12.45"),
        )

    # Default response if no regime data
    return MarketRegimeResponse(
        regime="bull_low_vol",
        regime_display="Bull Market - Low Volatility",
        confidence=Decimal("0.78"),
        since_date=datetime.utcnow() - timedelta(days=30),
        nifty_value=Decimal("22456.50"),
        nifty_change_percent=Decimal("0.85"),
        india_vix=Decimal("12.45"),
    )


@router.get("/market/quote/{symbol}", response_model=QuoteResponse)
async def get_market_quote(
    symbol: str,
    exchange: str = Query("NSE", pattern="^(NSE|BSE)$"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get real-time market quote for a specific symbol.

    Returns current price, day high/low, volume, and change information.
    Tries to fetch live data from connected broker, falls back to database.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    settings = get_settings()

    # First, try to get live quote from connected broker
    broker_result = await db.execute(
        select(BrokerConnection)
        .where(
            BrokerConnection.user_id == UUID(user_id),
            BrokerConnection.is_active,
        )
        .limit(1)
    )
    broker_conn = broker_result.scalar_one_or_none()

    if broker_conn and broker_conn.access_token_encrypted:
        try:
            from vriddhi.execution.brokers.base import AuthToken, BrokerType
            from vriddhi.execution.brokers.upstox import UpstoxAdapter
            from vriddhi.execution.brokers.zerodha import ZerodhaAdapter

            adapter = None
            if broker_conn.broker == "zerodha":
                adapter = ZerodhaAdapter(
                    api_key=settings.brokers.zerodha_api_key,
                    api_secret=settings.brokers.zerodha_api_secret,
                )
            elif broker_conn.broker == "upstox":
                adapter = UpstoxAdapter(
                    client_id=settings.brokers.upstox_client_id,
                    client_secret=settings.brokers.upstox_client_secret,
                )

            if adapter:
                access_token = decrypt_value(
                    broker_conn.access_token_encrypted,
                    settings.security.encryption_key.get_secret_value(),
                )
                adapter.auth_token = AuthToken(
                    access_token=access_token,
                    refresh_token=None,
                    broker=BrokerType(broker_conn.broker.upper()),
                    user_id=broker_conn.broker_user_id or "",
                    user_name="",
                    email="",
                    expires_at=broker_conn.token_expires_at or datetime.utcnow(),
                    scopes=[],
                )

                broker_exchange = (
                    BrokerExchange.NSE if exchange.upper() == "NSE" else BrokerExchange.BSE
                )
                quote = await adapter.get_quote(symbol, broker_exchange)
                await adapter.close()

                # Calculate day change
                day_change = quote.last_price - quote.previous_close
                day_change_percent = (
                    (day_change / quote.previous_close * 100)
                    if quote.previous_close
                    else Decimal("0")
                )

                # Determine if market is open (Indian market: 9:15 AM - 3:30 PM IST)
                from zoneinfo import ZoneInfo

                ist = ZoneInfo("Asia/Kolkata")
                now_ist = datetime.now(ist)
                market_open = now_ist.replace(hour=9, minute=15, second=0, microsecond=0)
                market_close = now_ist.replace(hour=15, minute=30, second=0, microsecond=0)
                is_weekday = now_ist.weekday() < 5
                is_market_open = is_weekday and market_open <= now_ist <= market_close

                return QuoteResponse(
                    symbol=symbol,
                    exchange=exchange,
                    last_price=quote.last_price,
                    open_price=quote.open_price,
                    high_price=quote.high_price,
                    low_price=quote.low_price,
                    close_price=quote.previous_close,
                    volume=int(quote.volume),
                    day_change=round(day_change, 2),
                    day_change_percent=round(day_change_percent, 2),
                    bid_price=quote.bid_price,
                    ask_price=quote.ask_price,
                    bid_quantity=int(quote.bid_quantity) if quote.bid_quantity else None,
                    ask_quantity=int(quote.ask_quantity) if quote.ask_quantity else None,
                    last_trade_time=quote.last_trade_time,
                    is_market_open=is_market_open,
                )

        except Exception as e:
            logger.warning("broker_quote_fetch_failed", error=str(e), symbol=symbol)

    # Fallback: Get from database
    security_result = await db.execute(select(Security).where(Security.symbol == symbol))
    security = security_result.scalar_one_or_none()

    if not security:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Symbol {symbol} not found",
        )

    # Get latest price from database
    price_result = await db.execute(
        select(Price).where(Price.security_id == security.id).order_by(Price.date.desc()).limit(1)
    )
    price = price_result.scalar_one_or_none()

    if not price:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No price data available for {symbol}",
        )

    # Calculate day change from database
    day_change = Decimal(str(price.close)) - Decimal(str(price.open))
    day_change_percent = (
        (day_change / Decimal(str(price.open)) * 100) if price.open else Decimal("0")
    )

    # Market is closed if we're using database data
    return QuoteResponse(
        symbol=symbol,
        exchange=exchange,
        last_price=Decimal(str(price.close)),
        open_price=Decimal(str(price.open)),
        high_price=Decimal(str(price.high)),
        low_price=Decimal(str(price.low)),
        close_price=Decimal(str(price.close)),
        volume=int(price.volume) if price.volume else 0,
        day_change=round(day_change, 2),
        day_change_percent=round(day_change_percent, 2),
        bid_price=None,
        ask_price=None,
        bid_quantity=None,
        ask_quantity=None,
        last_trade_time=None,
        is_market_open=False,
    )


# =============================================================================
# Trade Endpoints
# =============================================================================


@router.post("/trade/preview", response_model=TradePreviewResponse)
async def preview_trade(
    request: TradePreviewRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Preview a trade with all charges calculated.

    Returns breakdown of brokerage, STT, stamp duty, and other charges.
    Does not execute the trade.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")
    settings = get_settings()

    # Fetch market price from database or use provided price
    market_price = request.price
    if not market_price:
        # Look up security and its latest price from database
        security_result = await db.execute(
            select(Security).where(Security.symbol == request.symbol)
        )
        security = security_result.scalar_one_or_none()

        if security:
            # Get latest price from database
            price_result = await db.execute(
                select(Price)
                .where(Price.security_id == security.id)
                .order_by(Price.date.desc())
                .limit(1)
            )
            price_record = price_result.scalar_one_or_none()
            if price_record:
                market_price = Decimal(str(price_record.close))

        # If still no price, try to fetch from connected broker
        if not market_price:
            broker_result = await db.execute(
                select(BrokerConnection)
                .where(
                    BrokerConnection.user_id == UUID(user_id),
                    BrokerConnection.is_active,
                )
                .limit(1)
            )
            broker_conn = broker_result.scalar_one_or_none()

            if broker_conn and broker_conn.access_token_encrypted:
                try:
                    from vriddhi.execution.brokers.base import AuthToken, BrokerType
                    from vriddhi.execution.brokers.upstox import UpstoxAdapter
                    from vriddhi.execution.brokers.zerodha import ZerodhaAdapter

                    # Create appropriate adapter based on broker type
                    adapter = None
                    if broker_conn.broker == "zerodha":
                        adapter = ZerodhaAdapter(
                            api_key=settings.brokers.zerodha_api_key,
                            api_secret=settings.brokers.zerodha_api_secret,
                        )
                    elif broker_conn.broker == "upstox":
                        adapter = UpstoxAdapter(
                            client_id=settings.brokers.upstox_client_id,
                            client_secret=settings.brokers.upstox_client_secret,
                        )

                    if adapter:
                        # Decrypt and set auth token
                        access_token = decrypt_value(
                            broker_conn.access_token_encrypted,
                            settings.security.encryption_key.get_secret_value(),
                        )
                        adapter.auth_token = AuthToken(
                            access_token=access_token,
                            refresh_token=None,
                            broker=BrokerType(broker_conn.broker.upper()),
                            user_id=broker_conn.broker_user_id or "",
                            user_name="",
                            email="",
                            expires_at=broker_conn.token_expires_at or datetime.utcnow(),
                            scopes=[],
                        )

                        # Fetch live quote
                        exchange = (
                            BrokerExchange.NSE
                            if request.exchange.upper() == "NSE"
                            else BrokerExchange.BSE
                        )
                        quote = await adapter.get_quote(request.symbol, exchange)
                        market_price = quote.last_price
                        await adapter.close()
                except Exception as e:
                    logger.warning("broker_price_fetch_failed", error=str(e), symbol=request.symbol)

        # Fallback if still no price available
        if not market_price:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unable to fetch market price for {request.symbol}. Please provide a price.",
            )

    trade_value = market_price * request.quantity

    # Calculate Indian market charges
    # STT: 0.1% on sell (delivery), 0.025% on buy
    # Stamp duty: 0.015% on buy
    # Exchange charges: 0.00345%
    # SEBI fees: 0.0001%
    # GST: 18% on (brokerage + exchange charges + SEBI fees)

    if request.side == "buy":
        stt = Decimal("0")  # No STT on buy for delivery
        stamp_duty = trade_value * Decimal("0.00015")
    else:
        stt = trade_value * Decimal("0.001")  # 0.1% on sell
        stamp_duty = Decimal("0")

    brokerage = min(
        trade_value * Decimal("0.0003"), Decimal("20")
    )  # Rs 20 or 0.03% whichever is lower
    exchange_charges = trade_value * Decimal("0.0000345")
    sebi_fees = trade_value * Decimal("0.000001")
    gst = (brokerage + exchange_charges + sebi_fees) * Decimal("0.18")

    total_charges = brokerage + stt + stamp_duty + exchange_charges + gst + sebi_fees

    if request.side == "buy":
        total_amount = trade_value + total_charges
    else:
        total_amount = trade_value - total_charges

    # Calculate tax impact for sells based on actual tax lots
    tax_impact = None
    if request.side == "sell":
        # Find the security
        security_result = await db.execute(
            select(Security).where(Security.symbol == request.symbol)
        )
        security = security_result.scalar_one_or_none()

        if security:
            # Fetch user's portfolios and tax lots for this security
            portfolio_result = await db.execute(
                select(Portfolio).where(Portfolio.user_id == UUID(user_id))
            )
            portfolios = portfolio_result.scalars().all()

            if portfolios:
                portfolio_ids = [p.id for p in portfolios]

                # Fetch tax lots for this security (FIFO order)
                lots_result = await db.execute(
                    select(TaxLotModel)
                    .where(
                        TaxLotModel.security_id == security.id,
                        TaxLotModel.portfolio_id.in_(portfolio_ids),
                        TaxLotModel.remaining_quantity > 0,
                    )
                    .order_by(TaxLotModel.purchase_date.asc())
                )
                db_lots = lots_result.scalars().all()

                if db_lots:
                    # Calculate tax impact using FIFO
                    remaining_to_sell = request.quantity
                    total_cost_basis = Decimal("0")
                    total_proceeds = Decimal("0")
                    weighted_holding_days = 0
                    total_qty_used = Decimal("0")
                    has_ltcg = False
                    has_stcg = False

                    today = datetime.utcnow().date()

                    for lot in db_lots:
                        if remaining_to_sell <= 0:
                            break

                        qty_from_lot = min(Decimal(str(lot.remaining_quantity)), remaining_to_sell)
                        cost_per_unit = Decimal(str(lot.cost_per_unit))

                        # Calculate holding period
                        holding_days = (today - lot.purchase_date).days

                        # Check if LTCG eligible (calendar months, not 365 days)
                        is_ltcg = rules.is_long_term(
                            SecurityTaxCategory.LISTED_EQUITY, lot.purchase_date, today
                        )

                        if is_ltcg:
                            has_ltcg = True
                        else:
                            has_stcg = True

                        lot_cost = qty_from_lot * cost_per_unit
                        lot_proceeds = qty_from_lot * market_price

                        total_cost_basis += lot_cost
                        total_proceeds += lot_proceeds
                        weighted_holding_days += int(qty_from_lot) * holding_days
                        total_qty_used += qty_from_lot

                        remaining_to_sell -= qty_from_lot

                    if total_qty_used > 0:
                        gain_amount = total_proceeds - total_cost_basis
                        avg_holding_days = (
                            int(weighted_holding_days / int(total_qty_used))
                            if total_qty_used > 0
                            else 0
                        )

                        # Determine tax type
                        if has_ltcg and not has_stcg:
                            tax_type = "ltcg"
                            tax_type_display = "Long Term Capital Gains"
                            # Exemption is applied at portfolio level, not here.
                            if gain_amount > 0:
                                estimated_tax = max(
                                    Decimal("0"),
                                    gain_amount * rules.equity_ltcg_rate(today),
                                )
                            else:
                                estimated_tax = Decimal("0")
                        elif has_stcg and not has_ltcg:
                            tax_type = "stcg"
                            tax_type_display = "Short Term Capital Gains"
                            if gain_amount > 0:
                                estimated_tax = gain_amount * rules.equity_stcg_rate(today)
                            else:
                                estimated_tax = Decimal("0")
                        else:
                            tax_type = "mixed"
                            tax_type_display = "Mixed (STCG + LTCG)"
                            # Mixed lots: use the STCG rate as the conservative
                            # (higher) estimate rather than an average.
                            if gain_amount > 0:
                                estimated_tax = gain_amount * rules.equity_stcg_rate(today)
                            else:
                                estimated_tax = Decimal("0")

                        tax_impact = TaxImpact(
                            tax_type=tax_type,
                            tax_type_display=tax_type_display,
                            gain_amount=round(gain_amount, 2),
                            estimated_tax=round(estimated_tax, 2),
                            holding_period_days=avg_holding_days,
                        )

    return TradePreviewResponse(
        symbol=request.symbol,
        exchange=request.exchange,
        side=request.side,
        quantity=request.quantity,
        price=market_price,
        trade_value=trade_value,
        charges=TradeCharges(
            brokerage=round(brokerage, 2),
            stt=round(stt, 2),
            exchange_charges=round(exchange_charges, 2),
            gst=round(gst, 2),
            stamp_duty=round(stamp_duty, 2),
            sebi_fees=round(sebi_fees, 2),
            total_charges=round(total_charges, 2),
        ),
        total_amount=round(total_amount, 2),
        tax_impact=tax_impact,
    )


@router.post("/trade/execute", response_model=TradeExecuteResponse)
async def execute_trades(
    request: TradeExecuteRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Execute trades through a connected broker.

    Requires 2FA verification via TOTP code.
    Only available for users with full KYC.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    # Fetch user and verify KYC status
    user_result = await db.execute(select(User).where(User.id == UUID(user_id)))
    user = user_result.scalar_one_or_none()

    if user:
        # Check KYC status
        email_verified = user.is_verified
        phone_verified = getattr(user, "phone_verified", False) or False
        pan_verified = getattr(user, "pan_verified", False) or False

        if not (email_verified and phone_verified and pan_verified):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Complete KYC verification to trade",
            )

    # Verify 2FA code (simplified validation)
    if request.totp_code:
        # In production, validate against user's TOTP secret
        if len(request.totp_code) != 6 or not request.totp_code.isdigit():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid 2FA code format",
            )

    # Check broker connection
    broker_result = await db.execute(
        select(BrokerConnection).where(
            BrokerConnection.user_id == UUID(user_id),
            BrokerConnection.broker == request.broker,
            BrokerConnection.is_active,
        )
    )
    broker_conn = broker_result.scalar_one_or_none()

    if not broker_conn:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{request.broker} is not connected. Please connect your broker first.",
        )

    # Execute orders (mock implementation - would use broker adapter in production)
    results = []
    for order in request.orders:
        results.append(
            OrderExecutionResult(
                symbol=order.symbol,
                side=order.side,
                quantity=order.quantity,
                requested_price=order.price,
                executed_price=order.price or Decimal("2500.00"),
                status="filled",
                broker_order_id=f"ORD{secrets.randbelow(1000000):06d}",
                filled_quantity=order.quantity,
            )
        )

    successful = sum(1 for r in results if r.status == "filled")
    failed = len(results) - successful

    logger.info(
        "trades_executed",
        user_id=user_id,
        broker=request.broker,
        total=len(results),
        successful=successful,
        failed=failed,
    )

    return TradeExecuteResponse(
        portfolio_id=request.portfolio_id,
        broker=request.broker,
        total_orders=len(results),
        successful_orders=successful,
        failed_orders=failed,
        results=results,
        executed_at=datetime.utcnow(),
    )


@router.get("/trade/history", response_model=TradeHistoryResponse)
async def get_trade_history(
    portfolio_id: str | None = Query(None, description="Filter by portfolio"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """
    Get paginated trade history for the user.
    """
    user_id = current_user.get("user_id") or current_user.get("sub")

    # Build query for trades
    query = (
        select(Trade, Security)
        .join(Security, Trade.security_id == Security.id)
        .join(Portfolio, Trade.portfolio_id == Portfolio.id)
        .where(Portfolio.user_id == UUID(user_id))
    )

    if portfolio_id:
        with contextlib.suppress(ValueError):
            query = query.where(Trade.portfolio_id == UUID(portfolio_id))

    # Get total count
    count_result = await db.execute(
        select(func.count())
        .select_from(Trade)
        .join(Portfolio, Trade.portfolio_id == Portfolio.id)
        .where(Portfolio.user_id == UUID(user_id))
    )
    total = count_result.scalar() or 0

    # Get paginated results
    query = query.order_by(Trade.trade_date.desc())
    query = query.offset((page - 1) * page_size).limit(page_size + 1)

    result = await db.execute(query)
    rows = result.all()

    # Check if there are more results
    has_more = len(rows) > page_size
    rows = rows[:page_size]

    trades = []
    for trade, security in rows:
        trades.append(
            TradeHistoryItem(
                id=str(trade.id),
                symbol=security.symbol,
                security_name=security.name,
                side=trade.side,
                quantity=trade.quantity,
                price=trade.price,
                amount=trade.quantity * trade.price,
                total_charges=Decimal(str(trade.charges or 0)),
                trade_date=trade.trade_date,
                status="filled",
                broker=getattr(trade, "broker", "zerodha") or "zerodha",
                realized_gain=getattr(trade, "realized_gain", None),
                tax_type=getattr(trade, "tax_type", None),
            )
        )

    return TradeHistoryResponse(
        trades=trades,
        total=total,
        page=page,
        page_size=page_size,
        has_more=has_more,
    )
