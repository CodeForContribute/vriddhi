"""
Seed market data for the Markets feature.

This script populates the database with:
- NIFTY 50 stocks and their historical prices
- Sample mutual funds from AMFI
- FII/DII activity data
"""

import asyncio
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root / "src"))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from tensor_portfolio.config import settings
from tensor_portfolio.data.models import (
    Base, Security, SecurityType, Exchange, Price, MutualFundNAV, FIIDIIFlow
)
from tensor_portfolio.data.ingestion.yahoo_client import YahooFinanceClient


# NIFTY 50 stocks with sector info
NIFTY_50_STOCKS = [
    {"symbol": "RELIANCE", "name": "Reliance Industries Ltd", "sector": "Energy", "industry": "Oil & Gas Refining", "market_cap": "large"},
    {"symbol": "TCS", "name": "Tata Consultancy Services Ltd", "sector": "Information Technology", "industry": "IT Services", "market_cap": "large"},
    {"symbol": "HDFCBANK", "name": "HDFC Bank Ltd", "sector": "Financial Services", "industry": "Banks", "market_cap": "large"},
    {"symbol": "INFY", "name": "Infosys Ltd", "sector": "Information Technology", "industry": "IT Services", "market_cap": "large"},
    {"symbol": "ICICIBANK", "name": "ICICI Bank Ltd", "sector": "Financial Services", "industry": "Banks", "market_cap": "large"},
    {"symbol": "HINDUNILVR", "name": "Hindustan Unilever Ltd", "sector": "Consumer Goods", "industry": "FMCG", "market_cap": "large"},
    {"symbol": "ITC", "name": "ITC Ltd", "sector": "Consumer Goods", "industry": "FMCG", "market_cap": "large"},
    {"symbol": "SBIN", "name": "State Bank of India", "sector": "Financial Services", "industry": "Banks", "market_cap": "large"},
    {"symbol": "BHARTIARTL", "name": "Bharti Airtel Ltd", "sector": "Telecom", "industry": "Telecom Services", "market_cap": "large"},
    {"symbol": "KOTAKBANK", "name": "Kotak Mahindra Bank Ltd", "sector": "Financial Services", "industry": "Banks", "market_cap": "large"},
    {"symbol": "LT", "name": "Larsen & Toubro Ltd", "sector": "Construction", "industry": "Infrastructure", "market_cap": "large"},
    {"symbol": "AXISBANK", "name": "Axis Bank Ltd", "sector": "Financial Services", "industry": "Banks", "market_cap": "large"},
    {"symbol": "ASIANPAINT", "name": "Asian Paints Ltd", "sector": "Consumer Goods", "industry": "Paints", "market_cap": "large"},
    {"symbol": "MARUTI", "name": "Maruti Suzuki India Ltd", "sector": "Automobile", "industry": "Auto Manufacturers", "market_cap": "large"},
    {"symbol": "HCLTECH", "name": "HCL Technologies Ltd", "sector": "Information Technology", "industry": "IT Services", "market_cap": "large"},
    {"symbol": "SUNPHARMA", "name": "Sun Pharmaceutical Industries", "sector": "Healthcare", "industry": "Pharma", "market_cap": "large"},
    {"symbol": "TITAN", "name": "Titan Company Ltd", "sector": "Consumer Goods", "industry": "Jewelry", "market_cap": "large"},
    {"symbol": "BAJFINANCE", "name": "Bajaj Finance Ltd", "sector": "Financial Services", "industry": "NBFC", "market_cap": "large"},
    {"symbol": "WIPRO", "name": "Wipro Ltd", "sector": "Information Technology", "industry": "IT Services", "market_cap": "large"},
    {"symbol": "ULTRACEMCO", "name": "UltraTech Cement Ltd", "sector": "Construction", "industry": "Cement", "market_cap": "large"},
    {"symbol": "ONGC", "name": "Oil and Natural Gas Corporation", "sector": "Energy", "industry": "Oil & Gas Exploration", "market_cap": "large"},
    {"symbol": "NTPC", "name": "NTPC Ltd", "sector": "Utilities", "industry": "Power Generation", "market_cap": "large"},
    {"symbol": "TATAMOTORS", "name": "Tata Motors Ltd", "sector": "Automobile", "industry": "Auto Manufacturers", "market_cap": "large"},
    {"symbol": "POWERGRID", "name": "Power Grid Corporation of India", "sector": "Utilities", "industry": "Power Transmission", "market_cap": "large"},
    {"symbol": "M&M", "name": "Mahindra & Mahindra Ltd", "sector": "Automobile", "industry": "Auto Manufacturers", "market_cap": "large"},
    {"symbol": "JSWSTEEL", "name": "JSW Steel Ltd", "sector": "Metals", "industry": "Steel", "market_cap": "large"},
    {"symbol": "TATASTEEL", "name": "Tata Steel Ltd", "sector": "Metals", "industry": "Steel", "market_cap": "large"},
    {"symbol": "ADANIENT", "name": "Adani Enterprises Ltd", "sector": "Conglomerate", "industry": "Diversified", "market_cap": "large"},
    {"symbol": "ADANIPORTS", "name": "Adani Ports and SEZ Ltd", "sector": "Infrastructure", "industry": "Ports", "market_cap": "large"},
    {"symbol": "COALINDIA", "name": "Coal India Ltd", "sector": "Energy", "industry": "Mining", "market_cap": "large"},
    {"symbol": "TECHM", "name": "Tech Mahindra Ltd", "sector": "Information Technology", "industry": "IT Services", "market_cap": "large"},
    {"symbol": "DRREDDY", "name": "Dr. Reddy's Laboratories", "sector": "Healthcare", "industry": "Pharma", "market_cap": "large"},
    {"symbol": "HINDALCO", "name": "Hindalco Industries Ltd", "sector": "Metals", "industry": "Aluminum", "market_cap": "large"},
    {"symbol": "INDUSINDBK", "name": "IndusInd Bank Ltd", "sector": "Financial Services", "industry": "Banks", "market_cap": "large"},
    {"symbol": "CIPLA", "name": "Cipla Ltd", "sector": "Healthcare", "industry": "Pharma", "market_cap": "large"},
    {"symbol": "GRASIM", "name": "Grasim Industries Ltd", "sector": "Construction", "industry": "Cement", "market_cap": "large"},
    {"symbol": "DIVISLAB", "name": "Divi's Laboratories Ltd", "sector": "Healthcare", "industry": "Pharma", "market_cap": "large"},
    {"symbol": "BAJAJFINSV", "name": "Bajaj Finserv Ltd", "sector": "Financial Services", "industry": "Financial Services", "market_cap": "large"},
    {"symbol": "BRITANNIA", "name": "Britannia Industries Ltd", "sector": "Consumer Goods", "industry": "Food Products", "market_cap": "large"},
    {"symbol": "NESTLEIND", "name": "Nestle India Ltd", "sector": "Consumer Goods", "industry": "Food Products", "market_cap": "large"},
    {"symbol": "EICHERMOT", "name": "Eicher Motors Ltd", "sector": "Automobile", "industry": "Auto Manufacturers", "market_cap": "large"},
    {"symbol": "APOLLOHOSP", "name": "Apollo Hospitals Enterprise", "sector": "Healthcare", "industry": "Healthcare Services", "market_cap": "large"},
    {"symbol": "SBILIFE", "name": "SBI Life Insurance Company", "sector": "Financial Services", "industry": "Insurance", "market_cap": "large"},
    {"symbol": "BPCL", "name": "Bharat Petroleum Corporation", "sector": "Energy", "industry": "Oil & Gas Refining", "market_cap": "large"},
    {"symbol": "TATACONSUM", "name": "Tata Consumer Products Ltd", "sector": "Consumer Goods", "industry": "Food Products", "market_cap": "large"},
    {"symbol": "HDFCLIFE", "name": "HDFC Life Insurance Company", "sector": "Financial Services", "industry": "Insurance", "market_cap": "large"},
    {"symbol": "HEROMOTOCO", "name": "Hero MotoCorp Ltd", "sector": "Automobile", "industry": "Auto Manufacturers", "market_cap": "large"},
    {"symbol": "BAJAJ-AUTO", "name": "Bajaj Auto Ltd", "sector": "Automobile", "industry": "Auto Manufacturers", "market_cap": "large"},
    {"symbol": "SHRIRAMFIN", "name": "Shriram Finance Ltd", "sector": "Financial Services", "industry": "NBFC", "market_cap": "large"},
    {"symbol": "LTIM", "name": "LTIMindtree Ltd", "sector": "Information Technology", "industry": "IT Services", "market_cap": "large"},
]

# Sample Mutual Funds
SAMPLE_MUTUAL_FUNDS = [
    {"symbol": "SBIEGF", "name": "SBI Bluechip Fund - Direct Plan - Growth", "fund_house": "SBI Mutual Fund", "category": "Equity - Large Cap", "amfi_code": "119598"},
    {"symbol": "HDFCEF", "name": "HDFC Flexi Cap Fund - Direct Plan - Growth", "fund_house": "HDFC Mutual Fund", "category": "Equity - Flexi Cap", "amfi_code": "118989"},
    {"symbol": "ICICIEF", "name": "ICICI Prudential Bluechip Fund - Direct Plan - Growth", "fund_house": "ICICI Prudential Mutual Fund", "category": "Equity - Large Cap", "amfi_code": "120587"},
    {"symbol": "AXISLTEF", "name": "Axis Long Term Equity Fund - Direct Plan - Growth", "fund_house": "Axis Mutual Fund", "category": "Equity - ELSS", "amfi_code": "120465"},
    {"symbol": "PPFAS", "name": "Parag Parikh Flexi Cap Fund - Direct Plan - Growth", "fund_house": "PPFAS Mutual Fund", "category": "Equity - Flexi Cap", "amfi_code": "122639"},
    {"symbol": "MOTOSN50", "name": "Motilal Oswal Nifty 50 Index Fund - Direct Plan - Growth", "fund_house": "Motilal Oswal Mutual Fund", "category": "Index Funds", "amfi_code": "145954"},
    {"symbol": "UTINF", "name": "UTI Nifty 50 Index Fund - Direct Plan - Growth", "fund_house": "UTI Mutual Fund", "category": "Index Funds", "amfi_code": "120716"},
    {"symbol": "MIRAEF", "name": "Mirae Asset Emerging Bluechip Fund - Direct Plan - Growth", "fund_house": "Mirae Asset Mutual Fund", "category": "Equity - Large & Mid Cap", "amfi_code": "118834"},
    {"symbol": "KOTAKSTD", "name": "Kotak Standard Multicap Fund - Direct Plan - Growth", "fund_house": "Kotak Mutual Fund", "category": "Equity - Multi Cap", "amfi_code": "120166"},
    {"symbol": "NIPSMCF", "name": "Nippon India Small Cap Fund - Direct Plan - Growth", "fund_house": "Nippon India Mutual Fund", "category": "Equity - Small Cap", "amfi_code": "118778"},
]


async def get_db_session():
    """Create database session."""
    engine = create_async_engine(
        settings.database.async_url,
        echo=False,
    )
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return async_session()


async def seed_stocks(session: AsyncSession):
    """Seed NIFTY 50 stocks into the database."""
    print("Seeding NIFTY 50 stocks...")

    yahoo_client = YahooFinanceClient()
    end_date = date.today()
    start_date = end_date - timedelta(days=365)  # 1 year of data

    for stock_data in NIFTY_50_STOCKS:
        # Check if stock already exists
        result = await session.execute(
            select(Security).where(
                Security.symbol == stock_data["symbol"],
                Security.exchange == Exchange.NSE
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            print(f"  Stock {stock_data['symbol']} already exists, skipping...")
            security = existing
        else:
            # Create security
            security = Security(
                id=uuid4(),
                symbol=stock_data["symbol"],
                name=stock_data["name"],
                security_type=SecurityType.EQUITY,
                exchange=Exchange.NSE,
                sector=stock_data["sector"],
                industry=stock_data["industry"],
                market_cap_category=stock_data["market_cap"],
                is_active=True,
            )
            session.add(security)
            await session.flush()
            print(f"  Added stock: {stock_data['symbol']}")

        # Check if we have recent price data
        price_result = await session.execute(
            select(Price).where(Price.security_id == security.id).limit(1)
        )
        if price_result.scalar_one_or_none():
            print(f"  Price data exists for {stock_data['symbol']}, skipping...")
            continue

        # Fetch historical prices from Yahoo Finance
        yahoo_symbol = f"{stock_data['symbol']}.NS"
        print(f"  Fetching prices for {yahoo_symbol}...")

        try:
            df = yahoo_client.get_historical_prices(yahoo_symbol, start_date, end_date)

            if df is not None and not df.empty:
                # Add price records
                for _, row in df.iterrows():
                    price = Price(
                        security_id=security.id,
                        date=row["date"].date() if hasattr(row["date"], "date") else row["date"],
                        open=Decimal(str(row["open"])),
                        high=Decimal(str(row["high"])),
                        low=Decimal(str(row["low"])),
                        close=Decimal(str(row["close"])),
                        adj_close=Decimal(str(row.get("adj_close", row["close"]))),
                        volume=int(row["volume"]),
                    )
                    session.add(price)

                print(f"    Added {len(df)} price records for {stock_data['symbol']}")
            else:
                print(f"    No price data for {stock_data['symbol']}")

        except Exception as e:
            print(f"    Error fetching prices for {stock_data['symbol']}: {e}")

    await session.commit()
    print("Stocks seeding complete!")


async def seed_mutual_funds(session: AsyncSession):
    """Seed sample mutual funds into the database."""
    print("\nSeeding Mutual Funds...")

    for fund_data in SAMPLE_MUTUAL_FUNDS:
        # Check if fund already exists
        result = await session.execute(
            select(Security).where(
                Security.symbol == fund_data["symbol"],
                Security.security_type == SecurityType.MUTUAL_FUND
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            print(f"  Fund {fund_data['symbol']} already exists, skipping...")
            security = existing
        else:
            # Create security
            security = Security(
                id=uuid4(),
                symbol=fund_data["symbol"],
                name=fund_data["name"],
                security_type=SecurityType.MUTUAL_FUND,
                fund_house=fund_data["fund_house"],
                fund_category=fund_data["category"],
                amfi_code=fund_data["amfi_code"],
                is_active=True,
            )
            session.add(security)
            await session.flush()
            print(f"  Added fund: {fund_data['name'][:50]}...")

        # Check if we have NAV data
        nav_result = await session.execute(
            select(MutualFundNAV).where(MutualFundNAV.security_id == security.id).limit(1)
        )
        if nav_result.scalar_one_or_none():
            print(f"  NAV data exists for {fund_data['symbol']}, skipping...")
            continue

        # Add sample NAV data (simulated since AMFI API may be slow)
        import random
        base_nav = Decimal(str(random.uniform(50, 500)))
        today = date.today()

        for i in range(365):
            nav_date = today - timedelta(days=i)
            # Add some random variation
            daily_return = Decimal(str(random.uniform(-0.02, 0.025)))
            nav_value = base_nav * (1 + daily_return * i / 100)

            nav = MutualFundNAV(
                id=uuid4(),
                security_id=security.id,
                date=nav_date,
                nav=nav_value.quantize(Decimal("0.0001")),
                source="simulated",
            )
            session.add(nav)

        print(f"    Added 365 NAV records for {fund_data['symbol']}")

    await session.commit()
    print("Mutual Funds seeding complete!")


async def seed_fii_dii_data(session: AsyncSession):
    """Seed FII/DII activity data."""
    print("\nSeeding FII/DII data...")

    import random
    today = date.today()

    for i in range(90):  # 90 days of data
        flow_date = today - timedelta(days=i)

        # Skip weekends
        if flow_date.weekday() >= 5:
            continue

        # Check if data exists
        result = await session.execute(
            select(FIIDIIFlow).where(FIIDIIFlow.date == flow_date)
        )
        if result.scalar_one_or_none():
            continue

        # Generate realistic FII/DII data (in crores)
        fii_buy = Decimal(str(random.uniform(8000, 20000)))
        fii_sell = Decimal(str(random.uniform(7000, 19000)))
        dii_buy = Decimal(str(random.uniform(6000, 15000)))
        dii_sell = Decimal(str(random.uniform(5000, 14000)))

        flow = FIIDIIFlow(
            date=flow_date,
            fii_buy_value=fii_buy.quantize(Decimal("0.01")),
            fii_sell_value=fii_sell.quantize(Decimal("0.01")),
            fii_net_value=(fii_buy - fii_sell).quantize(Decimal("0.01")),
            dii_buy_value=dii_buy.quantize(Decimal("0.01")),
            dii_sell_value=dii_sell.quantize(Decimal("0.01")),
            dii_net_value=(dii_buy - dii_sell).quantize(Decimal("0.01")),
        )
        session.add(flow)

    await session.commit()
    print("FII/DII data seeding complete!")


async def seed_indices(session: AsyncSession):
    """Seed market indices."""
    print("\nSeeding Market Indices...")

    indices = [
        {"symbol": "NIFTY 50", "name": "NIFTY 50"},
        {"symbol": "SENSEX", "name": "S&P BSE SENSEX"},
        {"symbol": "NIFTY BANK", "name": "NIFTY Bank"},
        {"symbol": "NIFTY IT", "name": "NIFTY IT"},
        {"symbol": "NIFTY MIDCAP 100", "name": "NIFTY Midcap 100"},
    ]

    yahoo_client = YahooFinanceClient()
    yahoo_symbols = {
        "NIFTY 50": "^NSEI",
        "SENSEX": "^BSESN",
        "NIFTY BANK": "^NSEBANK",
        "NIFTY IT": "^CNXIT",
        "NIFTY MIDCAP 100": "NIFTYMIDCAP100.NS",
    }

    end_date = date.today()
    start_date = end_date - timedelta(days=365)

    for idx in indices:
        # Check if exists
        result = await session.execute(
            select(Security).where(
                Security.symbol == idx["symbol"],
                Security.security_type == SecurityType.INDEX
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            print(f"  Index {idx['symbol']} already exists, skipping...")
            security = existing
        else:
            security = Security(
                id=uuid4(),
                symbol=idx["symbol"],
                name=idx["name"],
                security_type=SecurityType.INDEX,
                is_active=True,
            )
            session.add(security)
            await session.flush()
            print(f"  Added index: {idx['symbol']}")

        # Check if price data exists
        price_result = await session.execute(
            select(Price).where(Price.security_id == security.id).limit(1)
        )
        if price_result.scalar_one_or_none():
            print(f"  Price data exists for {idx['symbol']}, skipping...")
            continue

        # Fetch historical data
        yahoo_symbol = yahoo_symbols.get(idx["symbol"])
        if yahoo_symbol:
            print(f"  Fetching prices for {yahoo_symbol}...")
            try:
                df = yahoo_client.get_historical_prices(yahoo_symbol, start_date, end_date)

                if df is not None and not df.empty:
                    for _, row in df.iterrows():
                        price = Price(
                            security_id=security.id,
                            date=row["date"].date() if hasattr(row["date"], "date") else row["date"],
                            open=Decimal(str(row["open"])),
                            high=Decimal(str(row["high"])),
                            low=Decimal(str(row["low"])),
                            close=Decimal(str(row["close"])),
                            adj_close=Decimal(str(row.get("adj_close", row["close"]))),
                            volume=int(row.get("volume", 0)),
                        )
                        session.add(price)
                    print(f"    Added {len(df)} price records for {idx['symbol']}")
            except Exception as e:
                print(f"    Error fetching prices for {idx['symbol']}: {e}")

    await session.commit()
    print("Indices seeding complete!")


async def main():
    """Main entry point."""
    print("=" * 60)
    print("Market Data Seeder")
    print("=" * 60)

    session = await get_db_session()

    try:
        await seed_indices(session)
        await seed_stocks(session)
        # Skip mutual funds - table doesn't exist yet
        # await seed_mutual_funds(session)
        await seed_fii_dii_data(session)

        print("\n" + "=" * 60)
        print("All market data seeding complete!")
        print("=" * 60)

    except Exception as e:
        print(f"\nError during seeding: {e}")
        import traceback
        traceback.print_exc()
        await session.rollback()
    finally:
        await session.close()


if __name__ == "__main__":
    asyncio.run(main())
