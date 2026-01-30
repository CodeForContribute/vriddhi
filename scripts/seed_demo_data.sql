-- ============================================================================
-- TENSOR PORTFOLIO - DEMO DATA SEED FILE
-- ============================================================================
-- This file populates the database with realistic demo data for:
-- 1. Client demos ("Try Demo" option)
-- 2. End-to-end testing of all features
-- 3. Verifying frontend and backend integration
--
-- Usage:
--   psql -h localhost -U postgres -d tensor_portfolio -f scripts/seed_demo_data.sql
--
-- Demo User Credentials:
--   Email: demo@tensorportfolio.com
--   Password: Demo@123456
-- ============================================================================

-- Start transaction
BEGIN;

-- ============================================================================
-- CLEANUP: TRUNCATE ALL TABLES (Fresh start for demo)
-- ============================================================================
-- Disable foreign key checks temporarily and truncate all tables
-- This gives us a completely clean slate for demo data

TRUNCATE TABLE
    notifications,
    watchlist_items,
    watchlists,
    trades,
    tax_lots,
    holdings,
    optimization_runs,
    portfolios,
    broker_connections,
    prices,
    factor_exposures,
    corporate_actions,
    fii_dii_flows,
    market_regime_states,
    securities,
    users
CASCADE;

-- Note: We're keeping alembic_version, alert_rules, audit_logs,
-- notification_preferences, reports, scheduled_reports, websocket_sessions
-- as they are system/config tables

-- ============================================================================
-- 1. DEMO USER
-- ============================================================================
-- Password: Demo@123456 (bcrypt hash)
INSERT INTO users (id, email, hashed_password, full_name, tax_slab, is_active, is_verified, created_at)
VALUES (
    'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
    'demo@tensorportfolio.com',
    '$2b$12$T4khmoJ.J9Y/6FLltUK5HOTluxeSueTT4a12q/GkXtNqPtYFfEK4a', -- Demo@123456
    'Demo User',
    '30%',
    true,
    true,
    NOW() - INTERVAL '90 days'
);

-- ============================================================================
-- 2. SECURITIES (Indian Stocks)
-- ============================================================================
-- Insert major Indian stocks (idempotent - skip if exists)
INSERT INTO securities (id, symbol, isin, name, security_type, exchange, sector, industry, market_cap_category, is_active)
VALUES
    -- Large Cap - Banking
    ('10000001-0000-0000-0000-000000000001', 'HDFCBANK', 'INE040A01034', 'HDFC Bank Ltd', 'equity', 'nse', 'Banking', 'Private Bank', 'large', true),
    ('10000001-0000-0000-0000-000000000002', 'ICICIBANK', 'INE090A01021', 'ICICI Bank Ltd', 'equity', 'nse', 'Banking', 'Private Bank', 'large', true),
    ('10000001-0000-0000-0000-000000000003', 'SBIN', 'INE062A01020', 'State Bank of India', 'equity', 'nse', 'Banking', 'Public Bank', 'large', true),
    ('10000001-0000-0000-0000-000000000004', 'KOTAKBANK', 'INE237A01028', 'Kotak Mahindra Bank', 'equity', 'nse', 'Banking', 'Private Bank', 'large', true),
    ('10000001-0000-0000-0000-000000000005', 'AXISBANK', 'INE238A01034', 'Axis Bank Ltd', 'equity', 'nse', 'Banking', 'Private Bank', 'large', true),

    -- Large Cap - IT
    ('10000001-0000-0000-0000-000000000011', 'TCS', 'INE467B01029', 'Tata Consultancy Services', 'equity', 'nse', 'Information Technology', 'IT Services', 'large', true),
    ('10000001-0000-0000-0000-000000000012', 'INFY', 'INE009A01021', 'Infosys Ltd', 'equity', 'nse', 'Information Technology', 'IT Services', 'large', true),
    ('10000001-0000-0000-0000-000000000013', 'WIPRO', 'INE075A01022', 'Wipro Ltd', 'equity', 'nse', 'Information Technology', 'IT Services', 'large', true),
    ('10000001-0000-0000-0000-000000000014', 'HCLTECH', 'INE860A01027', 'HCL Technologies', 'equity', 'nse', 'Information Technology', 'IT Services', 'large', true),
    ('10000001-0000-0000-0000-000000000015', 'TECHM', 'INE669C01036', 'Tech Mahindra', 'equity', 'nse', 'Information Technology', 'IT Services', 'large', true),

    -- Large Cap - Oil & Gas / Conglomerate
    ('10000001-0000-0000-0000-000000000021', 'RELIANCE', 'INE002A01018', 'Reliance Industries', 'equity', 'nse', 'Oil & Gas', 'Conglomerate', 'large', true),
    ('10000001-0000-0000-0000-000000000022', 'ONGC', 'INE213A01029', 'Oil & Natural Gas Corp', 'equity', 'nse', 'Oil & Gas', 'Exploration', 'large', true),
    ('10000001-0000-0000-0000-000000000023', 'BPCL', 'INE029A01011', 'Bharat Petroleum', 'equity', 'nse', 'Oil & Gas', 'Refining', 'large', true),

    -- Large Cap - FMCG
    ('10000001-0000-0000-0000-000000000031', 'HINDUNILVR', 'INE030A01027', 'Hindustan Unilever', 'equity', 'nse', 'FMCG', 'Personal Care', 'large', true),
    ('10000001-0000-0000-0000-000000000032', 'ITC', 'INE154A01025', 'ITC Ltd', 'equity', 'nse', 'FMCG', 'Tobacco & FMCG', 'large', true),
    ('10000001-0000-0000-0000-000000000033', 'NESTLEIND', 'INE239A01016', 'Nestle India', 'equity', 'nse', 'FMCG', 'Food Products', 'large', true),

    -- Large Cap - Pharma
    ('10000001-0000-0000-0000-000000000041', 'SUNPHARMA', 'INE044A01036', 'Sun Pharmaceutical', 'equity', 'nse', 'Pharmaceuticals', 'Pharma', 'large', true),
    ('10000001-0000-0000-0000-000000000042', 'DRREDDY', 'INE089A01023', 'Dr Reddys Laboratories', 'equity', 'nse', 'Pharmaceuticals', 'Pharma', 'large', true),
    ('10000001-0000-0000-0000-000000000043', 'CIPLA', 'INE059A01026', 'Cipla Ltd', 'equity', 'nse', 'Pharmaceuticals', 'Pharma', 'large', true),

    -- Large Cap - Auto
    ('10000001-0000-0000-0000-000000000051', 'MARUTI', 'INE585B01010', 'Maruti Suzuki India', 'equity', 'nse', 'Automobile', 'Passenger Vehicles', 'large', true),
    ('10000001-0000-0000-0000-000000000052', 'TATAMOTORS', 'INE155A01022', 'Tata Motors Ltd', 'equity', 'nse', 'Automobile', 'Commercial Vehicles', 'large', true),
    ('10000001-0000-0000-0000-000000000053', 'M&M', 'INE101A01026', 'Mahindra & Mahindra', 'equity', 'nse', 'Automobile', 'Utility Vehicles', 'large', true),

    -- Mid Cap additions
    ('10000001-0000-0000-0000-000000000061', 'BHARTIARTL', 'INE397D01024', 'Bharti Airtel', 'equity', 'nse', 'Telecom', 'Telecom Services', 'large', true),
    ('10000001-0000-0000-0000-000000000062', 'TITAN', 'INE280A01028', 'Titan Company Ltd', 'equity', 'nse', 'Consumer Goods', 'Jewelry & Watches', 'large', true),
    ('10000001-0000-0000-0000-000000000063', 'ADANIENT', 'INE423A01024', 'Adani Enterprises', 'equity', 'nse', 'Conglomerate', 'Diversified', 'large', true),

    -- Nifty 50 Index (for benchmark)
    ('10000001-0000-0000-0000-000000000100', 'NIFTY50', NULL, 'Nifty 50 Index', 'index', 'nse', NULL, NULL, NULL, true)
ON CONFLICT (symbol, exchange) DO UPDATE SET
    name = EXCLUDED.name,
    sector = EXCLUDED.sector,
    industry = EXCLUDED.industry,
    isin = COALESCE(EXCLUDED.isin, securities.isin);

-- ============================================================================
-- 3. PORTFOLIO
-- ============================================================================
INSERT INTO portfolios (id, user_id, name, description, risk_tolerance, is_active, created_at)
VALUES (
    'b1b2c3d4-e5f6-7890-abcd-ef1234567890',
    'a1b2c3d4-e5f6-7890-abcd-ef1234567890',
    'Primary Investment Portfolio',
    'Diversified long-term wealth creation portfolio focused on Indian equities',
    'moderate',
    true,
    NOW() - INTERVAL '60 days'
);

-- ============================================================================
-- 4. HOLDINGS (Diversified Portfolio - ~25 Lakhs)
-- ============================================================================
INSERT INTO holdings (id, portfolio_id, security_id, quantity, average_cost, total_cost_basis, current_weight, target_weight)
VALUES
    -- Banking (25% allocation)
    ('c1000001-0000-0000-0000-000000000001', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000001', 100, 1650.00, 165000.00, 0.066, 0.08),  -- HDFCBANK
    ('c1000001-0000-0000-0000-000000000002', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000002', 150, 1050.00, 157500.00, 0.063, 0.07),  -- ICICIBANK
    ('c1000001-0000-0000-0000-000000000003', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000003', 200, 750.00, 150000.00, 0.060, 0.06),   -- SBIN
    ('c1000001-0000-0000-0000-000000000004', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000004', 50, 1780.00, 89000.00, 0.036, 0.04),    -- KOTAKBANK

    -- IT (20% allocation)
    ('c1000001-0000-0000-0000-000000000011', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000011', 50, 3800.00, 190000.00, 0.076, 0.08),   -- TCS
    ('c1000001-0000-0000-0000-000000000012', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000012', 100, 1580.00, 158000.00, 0.063, 0.07),  -- INFY
    ('c1000001-0000-0000-0000-000000000013', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000013', 200, 480.00, 96000.00, 0.038, 0.05),    -- WIPRO

    -- Oil & Gas (15% allocation)
    ('c1000001-0000-0000-0000-000000000021', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000021', 125, 2400.00, 300000.00, 0.120, 0.12),  -- RELIANCE
    ('c1000001-0000-0000-0000-000000000022', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000022', 300, 280.00, 84000.00, 0.034, 0.03),    -- ONGC

    -- FMCG (15% allocation)
    ('c1000001-0000-0000-0000-000000000031', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000031', 75, 2650.00, 198750.00, 0.080, 0.08),   -- HINDUNILVR
    ('c1000001-0000-0000-0000-000000000032', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000032', 300, 450.00, 135000.00, 0.054, 0.07),   -- ITC

    -- Pharma (10% allocation)
    ('c1000001-0000-0000-0000-000000000041', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000041', 100, 1250.00, 125000.00, 0.050, 0.05),  -- SUNPHARMA
    ('c1000001-0000-0000-0000-000000000042', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000042', 25, 5800.00, 145000.00, 0.058, 0.05),   -- DRREDDY

    -- Auto (10% allocation)
    ('c1000001-0000-0000-0000-000000000051', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000051', 15, 10500.00, 157500.00, 0.063, 0.06),  -- MARUTI
    ('c1000001-0000-0000-0000-000000000052', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000052', 150, 850.00, 127500.00, 0.051, 0.05),   -- TATAMOTORS

    -- Telecom (5% allocation)
    ('c1000001-0000-0000-0000-000000000061', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000061', 100, 1450.00, 145000.00, 0.058, 0.05);  -- BHARTIARTL

-- Total invested: ~25 Lakhs

-- ============================================================================
-- 5. TAX LOTS (For tax tracking - mix of STCG and LTCG)
-- ============================================================================
-- Columns: id, portfolio_id, security_id, purchase_date, purchase_price, quantity, remaining_quantity, cost_basis, cost_per_unit, is_closed
INSERT INTO tax_lots (id, portfolio_id, security_id, purchase_date, purchase_price, quantity, remaining_quantity, cost_basis, cost_per_unit, is_closed)
VALUES
    -- LTCG eligible (purchased > 1 year ago)
    ('d1000001-0000-0000-0000-000000000001', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000001', CURRENT_DATE - INTERVAL '450 days', 1550.00, 50, 50, 77500.00, 1550.00, false),  -- HDFCBANK lot 1
    ('d1000001-0000-0000-0000-000000000002', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000001', CURRENT_DATE - INTERVAL '380 days', 1750.00, 50, 50, 87500.00, 1750.00, false),  -- HDFCBANK lot 2
    ('d1000001-0000-0000-0000-000000000003', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000021', CURRENT_DATE - INTERVAL '500 days', 2200.00, 75, 75, 165000.00, 2200.00, false), -- RELIANCE lot 1
    ('d1000001-0000-0000-0000-000000000004', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000011', CURRENT_DATE - INTERVAL '420 days', 3500.00, 30, 30, 105000.00, 3500.00, false), -- TCS lot 1
    ('d1000001-0000-0000-0000-000000000005', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000031', CURRENT_DATE - INTERVAL '400 days', 2500.00, 50, 50, 125000.00, 2500.00, false), -- HINDUNILVR

    -- Approaching LTCG (330-360 days - within 30 days of becoming LTCG)
    ('d1000001-0000-0000-0000-000000000011', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000002', CURRENT_DATE - INTERVAL '350 days', 1000.00, 100, 100, 100000.00, 1000.00, false), -- ICICIBANK
    ('d1000001-0000-0000-0000-000000000012', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000012', CURRENT_DATE - INTERVAL '345 days', 1500.00, 60, 60, 90000.00, 1500.00, false),  -- INFY

    -- STCG (< 1 year)
    ('d1000001-0000-0000-0000-000000000021', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000021', CURRENT_DATE - INTERVAL '180 days', 2800.00, 50, 50, 140000.00, 2800.00, false), -- RELIANCE lot 2
    ('d1000001-0000-0000-0000-000000000022', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000003', CURRENT_DATE - INTERVAL '200 days', 750.00, 200, 200, 150000.00, 750.00, false), -- SBIN
    ('d1000001-0000-0000-0000-000000000023', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000011', CURRENT_DATE - INTERVAL '150 days', 4200.00, 20, 20, 84000.00, 4200.00, false),  -- TCS lot 2
    ('d1000001-0000-0000-0000-000000000024', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000013', CURRENT_DATE - INTERVAL '90 days', 480.00, 200, 200, 96000.00, 480.00, false),   -- WIPRO
    ('d1000001-0000-0000-0000-000000000025', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000052', CURRENT_DATE - INTERVAL '120 days', 850.00, 150, 150, 127500.00, 850.00, false), -- TATAMOTORS

    -- Loss positions (for tax-loss harvesting demo)
    ('d1000001-0000-0000-0000-000000000031', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000002', CURRENT_DATE - INTERVAL '100 days', 1200.00, 50, 50, 60000.00, 1200.00, false),  -- ICICIBANK (bought high)
    ('d1000001-0000-0000-0000-000000000032', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000012', CURRENT_DATE - INTERVAL '80 days', 1750.00, 40, 40, 70000.00, 1750.00, false);   -- INFY (bought high)

-- ============================================================================
-- 6. HISTORICAL PRICES (1 year of data for charts)
-- ============================================================================
-- Generate realistic price data using a series

-- Helper: Generate 365 days of price data for each security
-- We'll use a procedural approach with DO block

DO $$
DECLARE
    sec_record RECORD;
    i INTEGER;
    base_price DECIMAL;
    daily_price DECIMAL;
    prev_close DECIMAL;
    daily_return DECIMAL;
    vol DECIMAL;
    trend DECIMAL;
BEGIN
    -- Define base prices and volatility for each security
    FOR sec_record IN
        SELECT id, symbol FROM securities
        WHERE id IN (
            '10000001-0000-0000-0000-000000000001', -- HDFCBANK
            '10000001-0000-0000-0000-000000000002', -- ICICIBANK
            '10000001-0000-0000-0000-000000000003', -- SBIN
            '10000001-0000-0000-0000-000000000004', -- KOTAKBANK
            '10000001-0000-0000-0000-000000000011', -- TCS
            '10000001-0000-0000-0000-000000000012', -- INFY
            '10000001-0000-0000-0000-000000000013', -- WIPRO
            '10000001-0000-0000-0000-000000000021', -- RELIANCE
            '10000001-0000-0000-0000-000000000022', -- ONGC
            '10000001-0000-0000-0000-000000000031', -- HINDUNILVR
            '10000001-0000-0000-0000-000000000032', -- ITC
            '10000001-0000-0000-0000-000000000041', -- SUNPHARMA
            '10000001-0000-0000-0000-000000000042', -- DRREDDY
            '10000001-0000-0000-0000-000000000051', -- MARUTI
            '10000001-0000-0000-0000-000000000052', -- TATAMOTORS
            '10000001-0000-0000-0000-000000000061', -- BHARTIARTL
            '10000001-0000-0000-0000-000000000100'  -- NIFTY50
        )
    LOOP
        -- Set base price based on symbol
        CASE sec_record.symbol
            WHEN 'HDFCBANK' THEN base_price := 1500; vol := 0.015; trend := 0.0003;
            WHEN 'ICICIBANK' THEN base_price := 950; vol := 0.018; trend := 0.0004;
            WHEN 'SBIN' THEN base_price := 650; vol := 0.02; trend := 0.0005;
            WHEN 'KOTAKBANK' THEN base_price := 1700; vol := 0.016; trend := 0.0002;
            WHEN 'TCS' THEN base_price := 3500; vol := 0.012; trend := 0.0003;
            WHEN 'INFY' THEN base_price := 1450; vol := 0.014; trend := 0.0003;
            WHEN 'WIPRO' THEN base_price := 420; vol := 0.018; trend := 0.0002;
            WHEN 'RELIANCE' THEN base_price := 2200; vol := 0.015; trend := 0.0004;
            WHEN 'ONGC' THEN base_price := 250; vol := 0.02; trend := 0.0003;
            WHEN 'HINDUNILVR' THEN base_price := 2500; vol := 0.01; trend := 0.0002;
            WHEN 'ITC' THEN base_price := 400; vol := 0.012; trend := 0.0004;
            WHEN 'SUNPHARMA' THEN base_price := 1150; vol := 0.016; trend := 0.0003;
            WHEN 'DRREDDY' THEN base_price := 5500; vol := 0.014; trend := 0.0002;
            WHEN 'MARUTI' THEN base_price := 9800; vol := 0.015; trend := 0.0003;
            WHEN 'TATAMOTORS' THEN base_price := 750; vol := 0.022; trend := 0.0005;
            WHEN 'BHARTIARTL' THEN base_price := 1350; vol := 0.016; trend := 0.0004;
            WHEN 'NIFTY50' THEN base_price := 21500; vol := 0.01; trend := 0.0003;
            ELSE base_price := 1000; vol := 0.015; trend := 0.0003;
        END CASE;

        prev_close := base_price;

        -- Generate 365 days of data
        FOR i IN 0..364 LOOP
            -- Skip weekends (simplified - just reduce frequency)
            IF EXTRACT(DOW FROM (CURRENT_DATE - i)) NOT IN (0, 6) THEN
                -- Random walk with trend
                daily_return := trend + vol * (RANDOM() - 0.5) * 2;
                daily_price := prev_close * (1 + daily_return);

                -- Calculate OHLC ensuring constraints: low <= open, low <= close, high >= open, high >= close
                DECLARE
                    open_price NUMERIC;
                    high_price NUMERIC;
                    low_price NUMERIC;
                BEGIN
                    open_price := daily_price * (1 + (RANDOM() - 0.5) * 0.01);  -- Open: close ± 0.5%
                    high_price := GREATEST(open_price, daily_price) * (1 + RANDOM() * 0.01);  -- High: max of open/close + 0-1%
                    low_price := LEAST(open_price, daily_price) * (1 - RANDOM() * 0.01);  -- Low: min of open/close - 0-1%

                    INSERT INTO prices (security_id, date, open, high, low, close, volume, adj_close, is_trading_day)
                    VALUES (
                        sec_record.id,
                        CURRENT_DATE - i,
                        open_price,
                        high_price,
                        low_price,
                        daily_price,
                        (RANDOM() * 5000000 + 1000000)::BIGINT,
                        daily_price,
                        true
                    )
                    ON CONFLICT (security_id, date) DO UPDATE SET
                        close = EXCLUDED.close,
                        high = EXCLUDED.high,
                        low = EXCLUDED.low,
                        open = EXCLUDED.open,
                        volume = EXCLUDED.volume;
                END;

                prev_close := daily_price;
            END IF;
        END LOOP;
    END LOOP;
END $$;

-- ============================================================================
-- 7. TRADES (Purchase history matching tax lots)
-- ============================================================================
-- Columns: id, portfolio_id, security_id, side, quantity, price, amount, brokerage, stt, total_charges, trade_date, broker
INSERT INTO trades (id, portfolio_id, security_id, side, quantity, price, amount, brokerage, stt, total_charges, trade_date, broker)
VALUES
    ('e1000001-0000-0000-0000-000000000001', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000001', 'buy', 50, 1550.00, 77500.00, 15.00, 7.75, 22.75, CURRENT_DATE - INTERVAL '450 days', 'zerodha'),
    ('e1000001-0000-0000-0000-000000000002', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000001', 'buy', 50, 1750.00, 87500.00, 17.50, 8.75, 26.25, CURRENT_DATE - INTERVAL '380 days', 'zerodha'),
    ('e1000001-0000-0000-0000-000000000003', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000021', 'buy', 75, 2200.00, 165000.00, 33.00, 16.50, 49.50, CURRENT_DATE - INTERVAL '500 days', 'zerodha'),
    ('e1000001-0000-0000-0000-000000000004', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000021', 'buy', 50, 2800.00, 140000.00, 28.00, 14.00, 42.00, CURRENT_DATE - INTERVAL '180 days', 'zerodha'),
    ('e1000001-0000-0000-0000-000000000005', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000011', 'buy', 30, 3500.00, 105000.00, 21.00, 10.50, 31.50, CURRENT_DATE - INTERVAL '420 days', 'zerodha'),
    ('e1000001-0000-0000-0000-000000000006', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000011', 'buy', 20, 4200.00, 84000.00, 16.80, 8.40, 25.20, CURRENT_DATE - INTERVAL '150 days', 'zerodha'),
    ('e1000001-0000-0000-0000-000000000007', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000002', 'buy', 100, 1000.00, 100000.00, 20.00, 10.00, 30.00, CURRENT_DATE - INTERVAL '350 days', 'groww'),
    ('e1000001-0000-0000-0000-000000000008', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000002', 'buy', 50, 1200.00, 60000.00, 12.00, 6.00, 18.00, CURRENT_DATE - INTERVAL '100 days', 'groww'),
    ('e1000001-0000-0000-0000-000000000009', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000012', 'buy', 60, 1500.00, 90000.00, 18.00, 9.00, 27.00, CURRENT_DATE - INTERVAL '345 days', 'zerodha'),
    ('e1000001-0000-0000-0000-000000000010', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000012', 'buy', 40, 1750.00, 70000.00, 14.00, 7.00, 21.00, CURRENT_DATE - INTERVAL '80 days', 'zerodha'),
    ('e1000001-0000-0000-0000-000000000011', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000003', 'buy', 200, 750.00, 150000.00, 30.00, 15.00, 45.00, CURRENT_DATE - INTERVAL '200 days', 'zerodha'),
    ('e1000001-0000-0000-0000-000000000012', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000031', 'buy', 50, 2500.00, 125000.00, 25.00, 12.50, 37.50, CURRENT_DATE - INTERVAL '400 days', 'groww'),
    ('e1000001-0000-0000-0000-000000000013', 'b1b2c3d4-e5f6-7890-abcd-ef1234567890', '10000001-0000-0000-0000-000000000052', 'buy', 150, 850.00, 127500.00, 25.50, 12.75, 38.25, CURRENT_DATE - INTERVAL '120 days', 'groww');

-- ============================================================================
-- 8. NOTIFICATIONS (Sample notifications)
-- ============================================================================
INSERT INTO notifications (id, user_id, category, priority, title, message, action_url, is_read, created_at)
VALUES
    ('f1000001-0000-0000-0000-000000000001', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', 'portfolio_alerts', 'high', 'Portfolio Rebalancing Suggested', 'Your portfolio allocation has drifted 5% from target. Consider rebalancing to maintain your risk profile.', '/optimize', false, NOW() - INTERVAL '2 hours'),
    ('f1000001-0000-0000-0000-000000000002', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', 'tax_notifications', 'medium', 'Tax-Loss Harvesting Opportunity', 'INFY has an unrealized loss of ₹8,000. Harvesting could save ₹1,200 in taxes.', '/tax', false, NOW() - INTERVAL '1 day'),
    ('f1000001-0000-0000-0000-000000000003', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', 'market_updates', 'low', 'Market Regime Change', 'The market has transitioned to a Bull Low Volatility regime. Your portfolio is well-positioned.', '/dashboard', true, NOW() - INTERVAL '3 days'),
    ('f1000001-0000-0000-0000-000000000004', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', 'price_alerts', 'medium', 'RELIANCE Near 52-Week High', 'Reliance Industries is trading within 2% of its 52-week high of ₹3,025.', '/markets', false, NOW() - INTERVAL '5 hours'),
    ('f1000001-0000-0000-0000-000000000005', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', 'risk_alerts', 'high', 'Sector Concentration Alert', 'Banking sector allocation exceeds 30% of your portfolio. Consider diversifying.', '/portfolio', true, NOW() - INTERVAL '5 days'),
    ('f1000001-0000-0000-0000-000000000006', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', 'tax_notifications', 'medium', 'LTCG Transition Alert', '3 positions will become LTCG eligible within 30 days. Plan your sales accordingly.', '/tax', false, NOW() - INTERVAL '12 hours');

-- ============================================================================
-- 9. WATCHLISTS
-- ============================================================================
INSERT INTO watchlists (id, user_id, name, description, is_default, created_at)
VALUES
    ('aa000001-0000-0000-0000-000000000001', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', 'My Watchlist', 'Default watchlist for tracking stocks', true, NOW() - INTERVAL '30 days'),
    ('aa000001-0000-0000-0000-000000000002', 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', 'High Growth', 'High growth potential stocks to buy on dips', false, NOW() - INTERVAL '20 days');

INSERT INTO watchlist_items (id, watchlist_id, symbol, item_type, notes, alert_price_above, alert_price_below)
VALUES
    ('bb000001-0000-0000-0000-000000000001', 'aa000001-0000-0000-0000-000000000001', 'BAJFINANCE', 'stock', 'Strong NBFC, waiting for correction', 7500.00, 6500.00),
    ('bb000001-0000-0000-0000-000000000002', 'aa000001-0000-0000-0000-000000000001', 'ASIANPAINT', 'stock', 'Premium valuation, accumulate on dips', 3500.00, 3000.00),
    ('bb000001-0000-0000-0000-000000000003', 'aa000001-0000-0000-0000-000000000001', 'PIDILITIND', 'stock', 'Market leader in adhesives', 3200.00, 2800.00),
    ('bb000001-0000-0000-0000-000000000004', 'aa000001-0000-0000-0000-000000000002', 'ZOMATO', 'stock', 'Food delivery leader, high growth', 200.00, 150.00),
    ('bb000001-0000-0000-0000-000000000005', 'aa000001-0000-0000-0000-000000000002', 'NYKAA', 'stock', 'Beauty e-commerce', 220.00, 170.00),
    ('bb000001-0000-0000-0000-000000000006', 'aa000001-0000-0000-0000-000000000002', 'DELHIVERY', 'stock', 'Logistics play on e-commerce growth', 500.00, 400.00);

-- ============================================================================
-- 10. MARKET REGIME STATES (For regime detection)
-- ============================================================================
-- Enum values: bull_low_vol, bull_high_vol, bear_low_vol, bear_high_vol, crisis
INSERT INTO market_regime_states (date, regime, regime_probabilities, features)
SELECT
    d::date,
    CASE
        WHEN RANDOM() < 0.4 THEN 'bull_low_vol'
        WHEN RANDOM() < 0.6 THEN 'bull_high_vol'
        WHEN RANDOM() < 0.8 THEN 'bear_low_vol'
        WHEN RANDOM() < 0.95 THEN 'bear_high_vol'
        ELSE 'crisis'
    END::marketregime,
    jsonb_build_object(
        'bull_low_vol', (RANDOM() * 0.3)::NUMERIC(4,3),
        'bull_high_vol', (RANDOM() * 0.3)::NUMERIC(4,3),
        'bear_low_vol', (RANDOM() * 0.2)::NUMERIC(4,3),
        'bear_high_vol', (RANDOM() * 0.15)::NUMERIC(4,3),
        'crisis', (RANDOM() * 0.05)::NUMERIC(4,3)
    ),
    jsonb_build_object(
        'vix', (12 + RANDOM() * 10)::NUMERIC(5,2),
        'fii_flow', ((-500 + RANDOM() * 1000)::NUMERIC(10,2)),
        'nifty_return_30d', ((-5 + RANDOM() * 15)::NUMERIC(5,2)),
        'advance_decline_ratio', (0.7 + RANDOM() * 0.6)::NUMERIC(4,2)
    )
FROM generate_series(CURRENT_DATE - INTERVAL '90 days', CURRENT_DATE, '1 day'::interval) AS d
WHERE EXTRACT(DOW FROM d) NOT IN (0, 6)  -- Skip weekends
ON CONFLICT (date) DO UPDATE SET
    regime = EXCLUDED.regime,
    regime_probabilities = EXCLUDED.regime_probabilities;

-- ============================================================================
-- 11. FACTOR EXPOSURES (For factor analysis charts)
-- ============================================================================
INSERT INTO factor_exposures (id, security_id, as_of_date, market_beta, size_beta, value_beta, momentum_beta, quality_beta, low_vol_beta, fii_ownership_beta, promoter_beta, psu_beta, liquidity_beta, export_beta, specific_risk)
SELECT
    gen_random_uuid(),
    s.id,
    CURRENT_DATE,
    -- Market beta
    CASE s.symbol
        WHEN 'HDFCBANK' THEN 0.95
        WHEN 'ICICIBANK' THEN 1.10
        WHEN 'SBIN' THEN 1.25
        WHEN 'TCS' THEN 0.85
        WHEN 'INFY' THEN 0.90
        WHEN 'RELIANCE' THEN 1.05
        WHEN 'HINDUNILVR' THEN 0.70
        WHEN 'ITC' THEN 0.75
        WHEN 'SUNPHARMA' THEN 0.80
        WHEN 'MARUTI' THEN 1.00
        WHEN 'TATAMOTORS' THEN 1.35
        WHEN 'BHARTIARTL' THEN 0.95
        ELSE 1.00
    END,
    CASE WHEN s.market_cap_category = 'large' THEN -0.20 ELSE 0.30 END,  -- Size beta
    CASE s.symbol WHEN 'ITC' THEN 0.40 WHEN 'SBIN' THEN 0.35 ELSE 0.10 END,  -- Value beta
    (RANDOM() * 0.4 - 0.1)::NUMERIC(8,4),  -- Momentum beta
    CASE s.symbol WHEN 'TCS' THEN 0.50 WHEN 'HINDUNILVR' THEN 0.60 ELSE 0.20 END,  -- Quality beta
    CASE s.symbol WHEN 'TATAMOTORS' THEN -0.40 WHEN 'SBIN' THEN -0.30 ELSE 0.10 END,  -- Low volatility beta
    (RANDOM() * 0.3)::NUMERIC(8,4),  -- FII ownership beta
    (RANDOM() * 0.4 + 0.3)::NUMERIC(8,4),  -- Promoter beta
    CASE s.symbol WHEN 'SBIN' THEN 0.80 WHEN 'ONGC' THEN 0.90 ELSE 0.00 END,  -- PSU beta
    CASE WHEN s.market_cap_category = 'large' THEN 0.30 ELSE -0.20 END,  -- Liquidity beta
    CASE s.symbol WHEN 'TCS' THEN 0.60 WHEN 'INFY' THEN 0.65 ELSE 0.10 END,  -- Export beta
    (0.15 + RANDOM() * 0.1)::NUMERIC(8,4)  -- Specific risk
FROM securities s
WHERE s.id IN (
    '10000001-0000-0000-0000-000000000001',
    '10000001-0000-0000-0000-000000000002',
    '10000001-0000-0000-0000-000000000003',
    '10000001-0000-0000-0000-000000000011',
    '10000001-0000-0000-0000-000000000012',
    '10000001-0000-0000-0000-000000000021',
    '10000001-0000-0000-0000-000000000031',
    '10000001-0000-0000-0000-000000000032',
    '10000001-0000-0000-0000-000000000041',
    '10000001-0000-0000-0000-000000000051',
    '10000001-0000-0000-0000-000000000052',
    '10000001-0000-0000-0000-000000000061'
)
ON CONFLICT (security_id, as_of_date) DO UPDATE SET
    market_beta = EXCLUDED.market_beta,
    quality_beta = EXCLUDED.quality_beta;

-- ============================================================================
-- 12. FII/DII FLOWS (For market analysis)
-- ============================================================================
INSERT INTO fii_dii_flows (date, fii_buy_value, fii_sell_value, fii_net_value, dii_buy_value, dii_sell_value, dii_net_value)
SELECT
    d::date,
    (8000 + RANDOM() * 4000)::NUMERIC(18,2),  -- FII Buy (8000-12000 Cr)
    (7000 + RANDOM() * 5000)::NUMERIC(18,2),  -- FII Sell (7000-12000 Cr)
    ((-1500 + RANDOM() * 3000))::NUMERIC(18,2),  -- FII Net (-1500 to 1500)
    (6000 + RANDOM() * 3000)::NUMERIC(18,2),  -- DII Buy
    (5000 + RANDOM() * 3000)::NUMERIC(18,2),  -- DII Sell
    ((500 + RANDOM() * 1500))::NUMERIC(18,2)   -- DII Net (usually positive)
FROM generate_series(CURRENT_DATE - INTERVAL '90 days', CURRENT_DATE, '1 day'::interval) AS d
WHERE EXTRACT(DOW FROM d) NOT IN (0, 6)  -- Skip weekends
ON CONFLICT (date) DO UPDATE SET
    fii_net_value = EXCLUDED.fii_net_value,
    dii_net_value = EXCLUDED.dii_net_value;

-- ============================================================================
-- 13. CORPORATE ACTIONS (Dividends for demo)
-- ============================================================================
-- Columns: id, security_id, action_type, ex_date, record_date, details (jsonb), adjustment_factor, is_processed
INSERT INTO corporate_actions (id, security_id, action_type, ex_date, record_date, details, adjustment_factor, is_processed)
VALUES
    ('cc000001-0000-0000-0000-000000000001', '10000001-0000-0000-0000-000000000011', 'dividend', (NOW() - INTERVAL '60 days')::date, (NOW() - INTERVAL '58 days')::date, '{"amount": 42.00, "description": "TCS Interim Dividend - Rs 42 per share"}'::jsonb, 1.0, true),
    ('cc000001-0000-0000-0000-000000000002', '10000001-0000-0000-0000-000000000032', 'dividend', (NOW() - INTERVAL '45 days')::date, (NOW() - INTERVAL '43 days')::date, '{"amount": 6.50, "description": "ITC Dividend - Rs 6.50 per share"}'::jsonb, 1.0, true),
    ('cc000001-0000-0000-0000-000000000003', '10000001-0000-0000-0000-000000000001', 'dividend', (NOW() - INTERVAL '30 days')::date, (NOW() - INTERVAL '28 days')::date, '{"amount": 19.50, "description": "HDFC Bank Dividend - Rs 19.50 per share"}'::jsonb, 1.0, true),
    ('cc000001-0000-0000-0000-000000000004', '10000001-0000-0000-0000-000000000012', 'dividend', (NOW() + INTERVAL '15 days')::date, (NOW() + INTERVAL '17 days')::date, '{"amount": 18.00, "description": "Infosys Final Dividend - Rs 18 per share (Upcoming)"}'::jsonb, 1.0, false),
    ('cc000001-0000-0000-0000-000000000005', '10000001-0000-0000-0000-000000000021', 'bonus', (NOW() - INTERVAL '180 days')::date, (NOW() - INTERVAL '178 days')::date, '{"ratio_numerator": 1, "ratio_denominator": 1, "description": "Reliance 1:1 Bonus Issue"}'::jsonb, 0.5, true);

-- ============================================================================
-- COMMIT TRANSACTION
-- ============================================================================
COMMIT;

-- ============================================================================
-- VERIFICATION QUERIES
-- ============================================================================
-- Run these to verify the seed data:

-- SELECT 'Users' as table_name, COUNT(*) as count FROM users WHERE email = 'demo@tensorportfolio.com'
-- UNION ALL SELECT 'Portfolios', COUNT(*) FROM portfolios WHERE user_id = 'a1b2c3d4-e5f6-7890-abcd-ef1234567890'
-- UNION ALL SELECT 'Holdings', COUNT(*) FROM holdings WHERE portfolio_id = 'b1b2c3d4-e5f6-7890-abcd-ef1234567890'
-- UNION ALL SELECT 'Tax Lots', COUNT(*) FROM tax_lots WHERE portfolio_id = 'b1b2c3d4-e5f6-7890-abcd-ef1234567890'
-- UNION ALL SELECT 'Trades', COUNT(*) FROM trades WHERE portfolio_id = 'b1b2c3d4-e5f6-7890-abcd-ef1234567890'
-- UNION ALL SELECT 'Prices (total)', COUNT(*) FROM prices
-- UNION ALL SELECT 'Notifications', COUNT(*) FROM notifications WHERE user_id = 'a1b2c3d4-e5f6-7890-abcd-ef1234567890'
-- UNION ALL SELECT 'Watchlist Items', COUNT(*) FROM watchlist_items
-- UNION ALL SELECT 'Market Regimes', COUNT(*) FROM market_regime_states
-- UNION ALL SELECT 'Factor Exposures', COUNT(*) FROM factor_exposures
-- UNION ALL SELECT 'FII/DII Flows', COUNT(*) FROM fii_dii_flows
-- UNION ALL SELECT 'Corporate Actions', COUNT(*) FROM corporate_actions;

-- ============================================================================
-- END OF SEED FILE
-- ============================================================================
