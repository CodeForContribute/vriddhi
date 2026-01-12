-- =============================================================================
-- Tensor Portfolio - TimescaleDB Optimization Script
--
-- Configures compression, continuous aggregates, and retention policies
-- for optimal time-series data management.
--
-- Run with: psql -d tensor_portfolio -f optimize_timescale.sql
-- =============================================================================

-- Verify TimescaleDB is loaded
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'timescaledb') THEN
        RAISE EXCEPTION 'TimescaleDB extension is not installed';
    END IF;
END $$;

-- =============================================================================
-- COMPRESSION POLICIES
-- =============================================================================

-- Enable compression on prices hypertable (after 7 days)
ALTER TABLE prices SET (
    timescaledb.compress,
    timescaledb.compress_segmentby = 'security_id',
    timescaledb.compress_orderby = 'date DESC'
);

SELECT add_compression_policy('prices', INTERVAL '7 days', if_not_exists => TRUE);

-- Enable compression on fii_dii_flows (after 30 days)
ALTER TABLE fii_dii_flows SET (
    timescaledb.compress,
    timescaledb.compress_orderby = 'date DESC'
);

SELECT add_compression_policy('fii_dii_flows', INTERVAL '30 days', if_not_exists => TRUE);

-- Enable compression on market_regime_states (after 30 days)
ALTER TABLE market_regime_states SET (
    timescaledb.compress,
    timescaledb.compress_orderby = 'date DESC'
);

SELECT add_compression_policy('market_regime_states', INTERVAL '30 days', if_not_exists => TRUE);

-- Enable compression on factor_returns (after 30 days)
ALTER TABLE factor_returns SET (
    timescaledb.compress,
    timescaledb.compress_orderby = 'date DESC'
);

SELECT add_compression_policy('factor_returns', INTERVAL '30 days', if_not_exists => TRUE);

-- =============================================================================
-- CONTINUOUS AGGREGATES
-- =============================================================================

-- Daily price summary by security
CREATE MATERIALIZED VIEW IF NOT EXISTS prices_daily_summary
WITH (timescaledb.continuous) AS
SELECT
    security_id,
    time_bucket('1 day', date) AS bucket,
    first(open, date) AS open,
    max(high) AS high,
    min(low) AS low,
    last(close, date) AS close,
    sum(volume) AS volume,
    last(adj_close, date) AS adj_close,
    avg(close) AS avg_price,
    -- Technical indicators
    (last(close, date) - first(open, date)) / NULLIF(first(open, date), 0) AS daily_return
FROM prices
GROUP BY security_id, time_bucket('1 day', date)
WITH NO DATA;

-- Weekly price summary for performance dashboards
CREATE MATERIALIZED VIEW IF NOT EXISTS prices_weekly_summary
WITH (timescaledb.continuous) AS
SELECT
    security_id,
    time_bucket('1 week', date) AS bucket,
    first(open, date) AS week_open,
    max(high) AS week_high,
    min(low) AS week_low,
    last(close, date) AS week_close,
    sum(volume) AS week_volume,
    avg(close) AS avg_close,
    count(*) AS trading_days
FROM prices
GROUP BY security_id, time_bucket('1 week', date)
WITH NO DATA;

-- Monthly price summary for long-term analysis
CREATE MATERIALIZED VIEW IF NOT EXISTS prices_monthly_summary
WITH (timescaledb.continuous) AS
SELECT
    security_id,
    time_bucket('1 month', date) AS bucket,
    first(open, date) AS month_open,
    max(high) AS month_high,
    min(low) AS month_low,
    last(close, date) AS month_close,
    sum(volume) AS month_volume,
    avg(close) AS avg_close,
    count(*) AS trading_days,
    -- Monthly return
    (last(close, date) - first(open, date)) / NULLIF(first(open, date), 0) AS monthly_return
FROM prices
GROUP BY security_id, time_bucket('1 month', date)
WITH NO DATA;

-- Daily FII/DII flow summary
CREATE MATERIALIZED VIEW IF NOT EXISTS fii_dii_daily_summary
WITH (timescaledb.continuous) AS
SELECT
    time_bucket('1 week', date) AS bucket,
    sum(fii_net_value) AS fii_weekly_net,
    sum(dii_net_value) AS dii_weekly_net,
    sum(fii_net_value + dii_net_value) AS total_weekly_net,
    avg(fii_net_value) AS fii_daily_avg,
    avg(dii_net_value) AS dii_daily_avg,
    count(*) AS trading_days
FROM fii_dii_flows
GROUP BY time_bucket('1 week', date)
WITH NO DATA;

-- Factor returns summary
CREATE MATERIALIZED VIEW IF NOT EXISTS factor_returns_monthly
WITH (timescaledb.continuous) AS
SELECT
    time_bucket('1 month', date) AS bucket,
    -- Cumulative returns using geometric mean approximation
    exp(sum(ln(1 + market))) - 1 AS market_return,
    exp(sum(ln(1 + size))) - 1 AS size_return,
    exp(sum(ln(1 + value))) - 1 AS value_return,
    exp(sum(ln(1 + momentum))) - 1 AS momentum_return,
    exp(sum(ln(1 + quality))) - 1 AS quality_return,
    exp(sum(ln(1 + low_vol))) - 1 AS low_vol_return,
    -- Volatility
    stddev(market) * sqrt(252) AS market_volatility,
    count(*) AS trading_days
FROM factor_returns
GROUP BY time_bucket('1 month', date)
WITH NO DATA;

-- =============================================================================
-- REFRESH POLICIES FOR CONTINUOUS AGGREGATES
-- =============================================================================

-- Refresh daily summary every hour, covering last 3 days
SELECT add_continuous_aggregate_policy('prices_daily_summary',
    start_offset => INTERVAL '3 days',
    end_offset => INTERVAL '1 hour',
    schedule_interval => INTERVAL '1 hour',
    if_not_exists => TRUE
);

-- Refresh weekly summary daily
SELECT add_continuous_aggregate_policy('prices_weekly_summary',
    start_offset => INTERVAL '2 weeks',
    end_offset => INTERVAL '1 day',
    schedule_interval => INTERVAL '1 day',
    if_not_exists => TRUE
);

-- Refresh monthly summary weekly
SELECT add_continuous_aggregate_policy('prices_monthly_summary',
    start_offset => INTERVAL '2 months',
    end_offset => INTERVAL '1 week',
    schedule_interval => INTERVAL '1 week',
    if_not_exists => TRUE
);

-- Refresh FII/DII summary daily
SELECT add_continuous_aggregate_policy('fii_dii_daily_summary',
    start_offset => INTERVAL '2 weeks',
    end_offset => INTERVAL '1 day',
    schedule_interval => INTERVAL '1 day',
    if_not_exists => TRUE
);

-- Refresh factor returns monthly
SELECT add_continuous_aggregate_policy('factor_returns_monthly',
    start_offset => INTERVAL '2 months',
    end_offset => INTERVAL '1 week',
    schedule_interval => INTERVAL '1 week',
    if_not_exists => TRUE
);

-- =============================================================================
-- DATA RETENTION POLICIES
-- =============================================================================

-- Keep raw price data for 5 years, then archive
SELECT add_retention_policy('prices', INTERVAL '5 years', if_not_exists => TRUE);

-- Keep FII/DII data for 3 years
SELECT add_retention_policy('fii_dii_flows', INTERVAL '3 years', if_not_exists => TRUE);

-- Keep market regime states for 3 years
SELECT add_retention_policy('market_regime_states', INTERVAL '3 years', if_not_exists => TRUE);

-- Keep factor returns for 5 years
SELECT add_retention_policy('factor_returns', INTERVAL '5 years', if_not_exists => TRUE);

-- =============================================================================
-- INITIAL REFRESH OF CONTINUOUS AGGREGATES
-- =============================================================================

-- Force initial refresh (this may take time on large datasets)
CALL refresh_continuous_aggregate('prices_daily_summary', NULL, NULL);
CALL refresh_continuous_aggregate('prices_weekly_summary', NULL, NULL);
CALL refresh_continuous_aggregate('prices_monthly_summary', NULL, NULL);
CALL refresh_continuous_aggregate('fii_dii_daily_summary', NULL, NULL);
CALL refresh_continuous_aggregate('factor_returns_monthly', NULL, NULL);

-- =============================================================================
-- STATISTICS UPDATE
-- =============================================================================

-- Analyze tables for query optimizer
ANALYZE prices;
ANALYZE fii_dii_flows;
ANALYZE market_regime_states;
ANALYZE factor_returns;
ANALYZE securities;
ANALYZE trades;
ANALYZE holdings;
ANALYZE tax_lots;

-- =============================================================================
-- VERIFY SETUP
-- =============================================================================

-- Show compression status
SELECT
    hypertable_name,
    compression_enabled,
    total_chunks,
    compressed_chunks,
    pg_size_pretty(before_compression_total_bytes) as before_compression,
    pg_size_pretty(after_compression_total_bytes) as after_compression,
    CASE
        WHEN before_compression_total_bytes > 0
        THEN round((1 - after_compression_total_bytes::numeric / before_compression_total_bytes) * 100, 2)
        ELSE 0
    END as compression_ratio_pct
FROM timescaledb_information.compression_settings
JOIN (
    SELECT
        hypertable_name,
        count(*) as total_chunks,
        count(*) FILTER (WHERE is_compressed) as compressed_chunks,
        sum(before_compression_total_bytes) as before_compression_total_bytes,
        sum(after_compression_total_bytes) as after_compression_total_bytes
    FROM timescaledb_information.chunks
    GROUP BY hypertable_name
) chunks USING (hypertable_name);

-- Show continuous aggregates
SELECT view_name, materialization_hypertable_name, compression_enabled
FROM timescaledb_information.continuous_aggregates;

-- Show retention policies
SELECT hypertable_name, schedule_interval, config
FROM timescaledb_information.jobs
WHERE proc_name = 'policy_retention';

-- Show compression policies
SELECT hypertable_name, schedule_interval, config
FROM timescaledb_information.jobs
WHERE proc_name = 'policy_compression';

COMMIT;
