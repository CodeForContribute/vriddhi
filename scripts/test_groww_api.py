#!/usr/bin/env python3
"""
Test script for Groww API integration.

This script tests:
1. Configuration loading from .env
2. Authentication with Groww API
3. Fetching portfolio/holdings data
4. Fetching positions and funds

Usage:
    cd /Users/raushrak/Documents/personal-projects/tensor-portfolio
    python scripts/test_groww_api.py

Make sure to set BROKER_GROWW_API_KEY and BROKER_GROWW_API_SECRET in .env file.
"""

import asyncio
import sys
import os
from pathlib import Path

# Add the src directory to Python path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")


def print_header(text: str) -> None:
    """Print a formatted header."""
    print("\n" + "=" * 60)
    print(f"  {text}")
    print("=" * 60)


def print_holding(holding, index: int) -> None:
    """Print holding details."""
    print(f"\n  [{index + 1}] {holding.symbol} ({holding.exchange.value})")
    print(f"      ISIN: {holding.isin or 'N/A'}")
    print(f"      Quantity: {holding.quantity}")
    print(f"      Avg Price: Rs. {holding.average_price:,.2f}")
    print(f"      Last Price: Rs. {holding.last_price:,.2f}")
    print(f"      Invested: Rs. {holding.invested_value:,.2f}")
    print(f"      Current Value: Rs. {holding.current_value:,.2f}")
    print(f"      P&L: Rs. {holding.pnl:,.2f} ({holding.pnl_percent:+.2f}%)")


async def test_groww_api():
    """Main test function for Groww API integration."""
    from tensor_portfolio.config import settings
    from tensor_portfolio.execution.brokers.groww import GrowwAdapter, create_groww_adapter

    print_header("Groww API Integration Test")

    # Check configuration
    print("\n[1] Checking configuration...")
    api_key = settings.brokers.groww_api_key
    api_secret = settings.brokers.groww_api_secret

    if api_key:
        print(f"    API Key: {api_key[:10]}...{api_key[-5:]}")
    else:
        print("    API Key: NOT SET")

    if api_secret:
        print(f"    API Secret: {api_secret[:20]}...{api_secret[-10:]}")
    else:
        print("    API Secret: NOT SET")

    if not api_key or not api_secret:
        print("\n    WARNING: Groww API credentials not configured!")
        print("    Set BROKER_GROWW_API_KEY and BROKER_GROWW_API_SECRET in .env file")
        print("\n    Running in paper trading mode for demonstration...")
        adapter = GrowwAdapter(paper_trading=True)
    else:
        print("\n    Credentials configured. Creating adapter...")
        adapter = create_groww_adapter(paper_trading=False)

    try:
        # Test authentication
        print_header("Testing Authentication")

        if adapter.auth_token:
            print(f"    Auth Token: Present")
            print(f"    User ID: {adapter.auth_token.user_id}")
            print(f"    Expires: {adapter.auth_token.expires_at}")
            print(f"    Is Expired: {adapter.auth_token.is_expired}")
        else:
            print("    Auth Token: Not available")

        # Test fetching holdings
        print_header("Fetching Holdings")

        try:
            holdings = await adapter.get_holdings()

            if holdings:
                print(f"\n    Found {len(holdings)} holdings:")
                total_invested = sum(h.invested_value for h in holdings)
                total_current = sum(h.current_value for h in holdings)
                total_pnl = total_current - total_invested

                for i, holding in enumerate(holdings):
                    print_holding(holding, i)

                print("\n" + "-" * 60)
                print(f"    PORTFOLIO SUMMARY:")
                print(f"    Total Invested: Rs. {total_invested:,.2f}")
                print(f"    Current Value:  Rs. {total_current:,.2f}")
                print(f"    Total P&L:      Rs. {total_pnl:,.2f} ({(total_pnl/total_invested*100) if total_invested > 0 else 0:+.2f}%)")
            else:
                print("\n    No holdings found.")
                print("    This could mean:")
                print("    - API call failed (check credentials)")
                print("    - Portfolio is empty")
                print("    - Using paper trading mode")

        except Exception as e:
            print(f"\n    Error fetching holdings: {e}")

        # Test fetching positions
        print_header("Fetching Positions")

        try:
            positions = await adapter.get_positions()

            if positions:
                print(f"\n    Found {len(positions)} positions:")
                for i, pos in enumerate(positions):
                    print(f"\n    [{i + 1}] {pos.symbol}")
                    print(f"        Quantity: {pos.quantity}")
                    print(f"        P&L: Rs. {pos.pnl:,.2f}")
            else:
                print("\n    No open positions found.")

        except Exception as e:
            print(f"\n    Error fetching positions: {e}")

        # Test fetching funds
        print_header("Fetching Funds")

        try:
            funds = await adapter.get_funds()

            print(f"\n    Available Cash:   Rs. {funds.get('available_cash', 0):,.2f}")
            print(f"    Available Margin: Rs. {funds.get('available_margin', 0):,.2f}")
            print(f"    Used Margin:      Rs. {funds.get('used_margin', 0):,.2f}")
            print(f"    Holdings Value:   Rs. {funds.get('holdings_value', 0):,.2f}")
            print(f"    Total Value:      Rs. {funds.get('total_value', 0):,.2f}")

        except Exception as e:
            print(f"\n    Error fetching funds: {e}")

        # Test fetching a quote (using public endpoint)
        print_header("Testing Quote Fetch (Public API)")

        try:
            from tensor_portfolio.execution.brokers.base import Exchange

            test_symbol = "RELIANCE"
            quote = await adapter.get_quote(test_symbol, Exchange.NSE)

            if quote.last_price > 0:
                print(f"\n    {test_symbol} Quote:")
                print(f"    Last Price: Rs. {quote.last_price:,.2f}")
                print(f"    Open:       Rs. {quote.open_price:,.2f}")
                print(f"    High:       Rs. {quote.high_price:,.2f}")
                print(f"    Low:        Rs. {quote.low_price:,.2f}")
                print(f"    Close:      Rs. {quote.close_price:,.2f}")
                print(f"    Volume:     {quote.volume:,}")
                print(f"    Change:     Rs. {quote.change:+,.2f} ({quote.change_percent:+.2f}%)")
            else:
                print(f"\n    Could not fetch quote for {test_symbol}")
                print("    (Public quote API may be unavailable)")

        except Exception as e:
            print(f"\n    Error fetching quote: {e}")

    finally:
        # Clean up
        await adapter.close()

    print_header("Test Complete")
    print("\n    Integration test finished.")
    print("    Check the output above for any errors or issues.\n")


if __name__ == "__main__":
    print("\nGroww API Integration Test Script")
    print("----------------------------------\n")

    # Run the async test function
    asyncio.run(test_groww_api())
