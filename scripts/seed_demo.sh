#!/bin/bash
# ============================================================================
# TENSOR PORTFOLIO - Demo Data Seeding Script
# ============================================================================
# This script seeds the database with demo data for testing and client demos.
#
# Usage:
#   ./scripts/seed_demo.sh [OPTIONS]
#
# Options:
#   --verify    Only verify the seed data without inserting
#   --clean     Remove demo data only (without re-seeding)
#   --help      Show this help message
#
# Environment Variables:
#   DATABASE_URL - PostgreSQL connection string
#                  Default: postgresql://postgres:postgres@localhost:5432/tensor_portfolio
# ============================================================================

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default database URL
DATABASE_URL="${DATABASE_URL:-postgresql://postgres:postgres@localhost:5432/tensor_portfolio}"

# Parse command line arguments
VERIFY_ONLY=false
CLEAN_ONLY=false

while [[ $# -gt 0 ]]; do
    case $1 in
        --verify)
            VERIFY_ONLY=true
            shift
            ;;
        --clean)
            CLEAN_ONLY=true
            shift
            ;;
        --help)
            head -25 "$0" | tail -20
            exit 0
            ;;
        *)
            echo -e "${RED}Unknown option: $1${NC}"
            exit 1
            ;;
    esac
done

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SQL_FILE="$SCRIPT_DIR/seed_demo_data.sql"

echo -e "${BLUE}============================================${NC}"
echo -e "${BLUE}   TENSOR PORTFOLIO - Demo Data Seeder${NC}"
echo -e "${BLUE}============================================${NC}"
echo ""

# Check if SQL file exists
if [[ ! -f "$SQL_FILE" ]]; then
    echo -e "${RED}Error: Seed file not found at $SQL_FILE${NC}"
    exit 1
fi

# Extract connection details from DATABASE_URL
# Format: postgresql://user:pass@host:port/dbname
if [[ $DATABASE_URL =~ postgresql://([^:]+):([^@]+)@([^:]+):([0-9]+)/(.+) ]]; then
    DB_USER="${BASH_REMATCH[1]}"
    DB_PASS="${BASH_REMATCH[2]}"
    DB_HOST="${BASH_REMATCH[3]}"
    DB_PORT="${BASH_REMATCH[4]}"
    DB_NAME="${BASH_REMATCH[5]}"
else
    echo -e "${RED}Error: Invalid DATABASE_URL format${NC}"
    exit 1
fi

export PGPASSWORD="$DB_PASS"

echo -e "Database: ${YELLOW}$DB_NAME${NC} @ ${YELLOW}$DB_HOST:$DB_PORT${NC}"
echo ""

# Verify mode
if $VERIFY_ONLY; then
    echo -e "${BLUE}Running verification queries...${NC}"
    echo ""

    psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -c "
        SELECT 'Users' as table_name, COUNT(*) as count FROM users WHERE email = 'demo@tensorportfolio.com'
        UNION ALL SELECT 'Portfolios', COUNT(*) FROM portfolios WHERE user_id = 'a1b2c3d4-e5f6-7890-abcd-ef1234567890'
        UNION ALL SELECT 'Holdings', COUNT(*) FROM holdings WHERE portfolio_id = 'b1b2c3d4-e5f6-7890-abcd-ef1234567890'
        UNION ALL SELECT 'Tax Lots', COUNT(*) FROM tax_lots WHERE portfolio_id = 'b1b2c3d4-e5f6-7890-abcd-ef1234567890'
        UNION ALL SELECT 'Trades', COUNT(*) FROM trades WHERE portfolio_id = 'b1b2c3d4-e5f6-7890-abcd-ef1234567890'
        UNION ALL SELECT 'Prices (total)', COUNT(*) FROM prices
        UNION ALL SELECT 'Notifications', COUNT(*) FROM notifications WHERE user_id = 'a1b2c3d4-e5f6-7890-abcd-ef1234567890'
        UNION ALL SELECT 'Watchlist Items', COUNT(*) FROM watchlist_items
        UNION ALL SELECT 'Market Regimes', COUNT(*) FROM market_regime_states
        UNION ALL SELECT 'Factor Exposures', COUNT(*) FROM factor_exposures
        UNION ALL SELECT 'FII/DII Flows', COUNT(*) FROM fii_dii_flows
        UNION ALL SELECT 'Corporate Actions', COUNT(*) FROM corporate_actions
        ORDER BY table_name;
    "

    echo ""
    echo -e "${GREEN}Verification complete!${NC}"
    exit 0
fi

# Clean only mode
if $CLEAN_ONLY; then
    echo -e "${YELLOW}Cleaning demo data...${NC}"

    psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -c "
        DELETE FROM notifications WHERE user_id IN (SELECT id FROM users WHERE email = 'demo@tensorportfolio.com');
        DELETE FROM watchlist_items WHERE watchlist_id IN (SELECT id FROM watchlists WHERE user_id IN (SELECT id FROM users WHERE email = 'demo@tensorportfolio.com'));
        DELETE FROM watchlists WHERE user_id IN (SELECT id FROM users WHERE email = 'demo@tensorportfolio.com');
        DELETE FROM trades WHERE portfolio_id IN (SELECT id FROM portfolios WHERE user_id IN (SELECT id FROM users WHERE email = 'demo@tensorportfolio.com'));
        DELETE FROM tax_lots WHERE portfolio_id IN (SELECT id FROM portfolios WHERE user_id IN (SELECT id FROM users WHERE email = 'demo@tensorportfolio.com'));
        DELETE FROM holdings WHERE portfolio_id IN (SELECT id FROM portfolios WHERE user_id IN (SELECT id FROM users WHERE email = 'demo@tensorportfolio.com'));
        DELETE FROM optimization_runs WHERE portfolio_id IN (SELECT id FROM portfolios WHERE user_id IN (SELECT id FROM users WHERE email = 'demo@tensorportfolio.com'));
        DELETE FROM portfolios WHERE user_id IN (SELECT id FROM users WHERE email = 'demo@tensorportfolio.com');
        DELETE FROM broker_connections WHERE user_id IN (SELECT id FROM users WHERE email = 'demo@tensorportfolio.com');
        DELETE FROM device_tokens WHERE user_id IN (SELECT id FROM users WHERE email = 'demo@tensorportfolio.com');
        DELETE FROM users WHERE email = 'demo@tensorportfolio.com';
    " 2>/dev/null

    echo -e "${GREEN}Demo data cleaned!${NC}"
    exit 0
fi

# Run the seed file
echo -e "${BLUE}Seeding demo data...${NC}"
echo ""

psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -f "$SQL_FILE"

echo ""
echo -e "${GREEN}============================================${NC}"
echo -e "${GREEN}   Demo data seeded successfully!${NC}"
echo -e "${GREEN}============================================${NC}"
echo ""
echo -e "Demo User Credentials:"
echo -e "  Email:    ${YELLOW}demo@tensorportfolio.com${NC}"
echo -e "  Password: ${YELLOW}Demo@123456${NC}"
echo ""
echo -e "To verify the data, run:"
echo -e "  ${BLUE}./scripts/seed_demo.sh --verify${NC}"
echo ""
