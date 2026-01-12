# Tensor Portfolio - Database Schema Documentation

This document provides comprehensive documentation of the Tensor Portfolio database schema, built on PostgreSQL with TimescaleDB for time-series data.

## Table of Contents

1. [Overview](#overview)
2. [Entity Relationship Diagram](#entity-relationship-diagram)
3. [Enum Types](#enum-types)
4. [Core Tables](#core-tables)
5. [Time-Series Tables (Hypertables)](#time-series-tables-hypertables)
6. [Indexes](#indexes)
7. [Data Retention](#data-retention)
8. [Common Queries](#common-queries)

---

## Overview

### Database Technology
- **Primary Database**: PostgreSQL 15+
- **Time-Series Extension**: TimescaleDB 2.13+
- **Migration Tool**: Alembic

### Key Features
- UUID primary keys for all entities
- TimescaleDB hypertables for time-series data
- Automatic compression for historical data
- JSONB columns for flexible schema
- Audit logging for compliance

---

## Entity Relationship Diagram

```
                                    ┌─────────────────┐
                                    │     users       │
                                    │─────────────────│
                                    │ id (PK)         │
                                    │ email           │
                                    │ hashed_password │
                                    │ full_name       │
                                    │ pan_encrypted   │
                                    └────────┬────────┘
                                             │
              ┌──────────────────────────────┼──────────────────────────────┐
              │                              │                              │
              ▼                              ▼                              ▼
┌─────────────────────┐         ┌─────────────────────┐         ┌─────────────────────┐
│ broker_connections  │         │     portfolios      │         │    audit_logs       │
│─────────────────────│         │─────────────────────│         │─────────────────────│
│ id (PK)             │         │ id (PK)             │         │ id (PK)             │
│ user_id (FK)        │         │ user_id (FK)        │         │ user_id (FK)        │
│ broker              │         │ name                │         │ action              │
│ access_token_enc    │         │ risk_tolerance      │         │ entity_type         │
└─────────────────────┘         │ benchmark_id (FK)   │         └─────────────────────┘
                                └────────┬────────────┘
                                         │
              ┌──────────────────────────┬┴─────────────────────────┐
              │                          │                          │
              ▼                          ▼                          ▼
┌─────────────────────┐     ┌─────────────────────┐     ┌─────────────────────┐
│      holdings       │     │       trades        │     │ optimization_runs   │
│─────────────────────│     │─────────────────────│     │─────────────────────│
│ id (PK)             │     │ id (PK)             │     │ id (PK)             │
│ portfolio_id (FK)   │     │ portfolio_id (FK)   │     │ portfolio_id (FK)   │
│ security_id (FK)    │     │ security_id (FK)    │     │ risk_aversion       │
│ quantity            │     │ side                │     │ expected_return     │
│ average_cost        │     │ quantity            │     │ recommended_weights │
└─────────────────────┘     │ price               │     └─────────────────────┘
                            └────────┬────────────┘
                                     │
              ┌──────────────────────┴──────────────────────┐
              │                                             │
              ▼                                             ▼
┌─────────────────────┐                         ┌─────────────────────┐
│      tax_lots       │                         │    securities       │
│─────────────────────│                         │─────────────────────│
│ id (PK)             │                         │ id (PK)             │
│ portfolio_id (FK)   │                         │ symbol              │
│ security_id (FK)    │                         │ isin                │
│ purchase_date       │                         │ name                │
│ remaining_quantity  │                         │ security_type       │
└─────────────────────┘                         │ sector              │
                                                └────────┬────────────┘
                                                         │
              ┌──────────────────────────────────────────┬┴─────────────────────┐
              │                                          │                      │
              ▼                                          ▼                      ▼
┌─────────────────────┐                    ┌─────────────────────┐  ┌─────────────────────┐
│      prices         │                    │ corporate_actions   │  │  factor_exposures   │
│ [HYPERTABLE]        │                    │─────────────────────│  │─────────────────────│
│─────────────────────│                    │ id (PK)             │  │ id (PK)             │
│ security_id (FK,PK) │                    │ security_id (FK)    │  │ security_id (FK)    │
│ date (PK)           │                    │ action_type         │  │ as_of_date          │
│ open/high/low/close │                    │ ex_date             │  │ market_beta         │
│ volume              │                    │ details (JSONB)     │  │ size_beta           │
└─────────────────────┘                    └─────────────────────┘  └─────────────────────┘
```

### Additional Time-Series Tables

```
┌─────────────────────┐     ┌─────────────────────┐     ┌─────────────────────┐
│   fii_dii_flows     │     │market_regime_states │     │   factor_returns    │
│   [HYPERTABLE]      │     │    [HYPERTABLE]     │     │    [HYPERTABLE]     │
│─────────────────────│     │─────────────────────│     │─────────────────────│
│ date (PK)           │     │ date (PK)           │     │ date (PK)           │
│ fii_buy/sell/net    │     │ regime              │     │ market              │
│ dii_buy/sell/net    │     │ regime_probabilities│     │ size/value/momentum │
└─────────────────────┘     │ features (JSONB)    │     │ quality/low_vol/... │
                            └─────────────────────┘     └─────────────────────┘
```

---

## Enum Types

### security_type
```sql
CREATE TYPE securitytype AS ENUM ('equity', 'mutual_fund', 'etf', 'bond', 'index');
```
| Value | Description |
|-------|-------------|
| equity | Individual stocks |
| mutual_fund | Mutual fund schemes |
| etf | Exchange Traded Funds |
| bond | Fixed income securities |
| index | Market indices (for benchmarks) |

### exchange
```sql
CREATE TYPE exchange AS ENUM ('nse', 'bse');
```
| Value | Description |
|-------|-------------|
| nse | National Stock Exchange |
| bse | Bombay Stock Exchange |

### corporate_action_type
```sql
CREATE TYPE corporateactiontype AS ENUM
  ('dividend', 'bonus', 'split', 'rights', 'merger', 'buyback', 'delisting');
```

### order_side
```sql
CREATE TYPE orderside AS ENUM ('buy', 'sell');
```

### order_status
```sql
CREATE TYPE orderstatus AS ENUM
  ('pending', 'placed', 'partial', 'filled', 'cancelled', 'rejected');
```

### tax_type
```sql
CREATE TYPE taxtype AS ENUM ('stcg', 'ltcg', 'debt_gain');
```
| Value | Description | Holding Period |
|-------|-------------|----------------|
| stcg | Short Term Capital Gains | < 12 months (equity) |
| ltcg | Long Term Capital Gains | >= 12 months (equity) |
| debt_gain | Debt fund gains | Based on slab |

### market_regime
```sql
CREATE TYPE marketregime AS ENUM
  ('bull_low_vol', 'bull_high_vol', 'bear_low_vol', 'bear_high_vol', 'crisis');
```

---

## Core Tables

### users

Primary user account table.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| id | UUID | NO | Primary key |
| email | VARCHAR(255) | NO | Unique login email |
| hashed_password | VARCHAR(255) | NO | bcrypt hashed password |
| full_name | VARCHAR(255) | NO | User's full name |
| pan_encrypted | TEXT | YES | Encrypted PAN number |
| phone_encrypted | TEXT | YES | Encrypted phone number |
| tax_slab | VARCHAR(20) | NO | Tax slab (default: 30%) |
| financial_year_start | INTEGER | NO | FY start month (default: 4) |
| is_active | BOOLEAN | NO | Account active flag |
| is_verified | BOOLEAN | NO | Email verified flag |
| created_at | TIMESTAMPTZ | NO | Account creation time |
| updated_at | TIMESTAMPTZ | NO | Last update time |
| last_login_at | TIMESTAMPTZ | YES | Last login timestamp |

**Indexes:**
- `ix_users_email` (email) - UNIQUE

---

### broker_connections

Stores broker API credentials for trading.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| id | UUID | NO | Primary key |
| user_id | UUID | NO | FK to users |
| broker | VARCHAR(50) | NO | Broker name (zerodha, upstox, etc.) |
| access_token_encrypted | TEXT | NO | Encrypted OAuth token |
| refresh_token_encrypted | TEXT | YES | Encrypted refresh token |
| token_expires_at | TIMESTAMPTZ | YES | Token expiration time |
| broker_user_id | VARCHAR(100) | YES | User ID at broker |
| is_active | BOOLEAN | NO | Connection active flag |
| created_at | TIMESTAMPTZ | NO | Creation time |
| updated_at | TIMESTAMPTZ | NO | Last update time |

**Constraints:**
- `uq_user_broker` (user_id, broker) - UNIQUE

---

### securities

Master list of tradeable securities.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| id | UUID | NO | Primary key |
| symbol | VARCHAR(50) | NO | Trading symbol |
| isin | VARCHAR(12) | YES | ISIN code (unique) |
| name | VARCHAR(255) | NO | Security name |
| security_type | securitytype | NO | Type of security |
| exchange | exchange | YES | Primary exchange |
| amfi_code | VARCHAR(20) | YES | AMFI code for MFs |
| fund_house | VARCHAR(255) | YES | AMC name for MFs |
| fund_category | VARCHAR(100) | YES | MF category |
| sector | VARCHAR(100) | YES | Industry sector |
| industry | VARCHAR(100) | YES | Specific industry |
| market_cap_category | VARCHAR(20) | YES | Large/Mid/Small cap |
| lot_size | INTEGER | NO | Minimum lot size |
| tick_size | DECIMAL(10,4) | NO | Price tick size |
| is_fo_enabled | BOOLEAN | NO | F&O trading available |
| is_active | BOOLEAN | NO | Currently listed |
| listing_date | DATE | YES | IPO/listing date |
| delisting_date | DATE | YES | Delisting date (if any) |
| created_at | TIMESTAMPTZ | NO | Creation time |
| updated_at | TIMESTAMPTZ | NO | Last update time |

**Indexes:**
- `ix_securities_symbol` (symbol)
- `ix_securities_security_type` (security_type)
- `ix_securities_sector` (sector)
- `ix_securities_symbol_type` (symbol, security_type)

**Constraints:**
- `uq_symbol_exchange` (symbol, exchange) - UNIQUE

---

### portfolios

User portfolio definitions.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| id | UUID | NO | Primary key |
| user_id | UUID | NO | FK to users |
| name | VARCHAR(100) | NO | Portfolio name |
| description | TEXT | YES | Description |
| risk_tolerance | VARCHAR(20) | NO | conservative/moderate/aggressive |
| benchmark_id | UUID | YES | FK to securities (index) |
| constraints | JSONB | NO | Optimization constraints |
| is_active | BOOLEAN | NO | Active portfolio flag |
| created_at | TIMESTAMPTZ | NO | Creation time |
| updated_at | TIMESTAMPTZ | NO | Last update time |

**Constraints JSONB Example:**
```json
{
  "max_position_size": 0.15,
  "sector_limits": {
    "IT": 0.30,
    "Banking": 0.25
  },
  "excluded_securities": ["ADANI*"],
  "min_market_cap": "large"
}
```

---

### holdings

Current portfolio positions.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| id | UUID | NO | Primary key |
| portfolio_id | UUID | NO | FK to portfolios |
| security_id | UUID | NO | FK to securities |
| quantity | DECIMAL(18,4) | NO | Number of units held |
| average_cost | DECIMAL(14,4) | NO | Average purchase price |
| total_cost_basis | DECIMAL(18,4) | NO | Total cost basis |
| current_weight | DECIMAL(8,6) | YES | Current portfolio weight |
| target_weight | DECIMAL(8,6) | YES | Target weight from optimization |
| updated_at | TIMESTAMPTZ | NO | Last update time |

**Constraints:**
- `uq_portfolio_security` (portfolio_id, security_id) - UNIQUE

---

### trades

Trade execution history.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| id | UUID | NO | Primary key |
| portfolio_id | UUID | NO | FK to portfolios |
| security_id | UUID | NO | FK to securities |
| side | orderside | NO | buy/sell |
| quantity | DECIMAL(18,4) | NO | Trade quantity |
| price | DECIMAL(14,4) | NO | Execution price |
| amount | DECIMAL(18,4) | NO | Total amount |
| brokerage | DECIMAL(12,4) | NO | Brokerage fee |
| stt | DECIMAL(12,4) | NO | Securities Transaction Tax |
| stamp_duty | DECIMAL(12,4) | NO | Stamp duty |
| exchange_fees | DECIMAL(12,4) | NO | Exchange transaction charges |
| gst | DECIMAL(12,4) | NO | GST on brokerage |
| total_charges | DECIMAL(12,4) | NO | Total transaction costs |
| trade_date | DATE | NO | Trade execution date |
| settlement_date | DATE | YES | T+1/T+2 settlement |
| status | orderstatus | NO | Order status |
| broker | VARCHAR(50) | YES | Executing broker |
| broker_order_id | VARCHAR(100) | YES | Broker's order ID |
| realized_gain | DECIMAL(18,4) | YES | P&L on sell trades |
| tax_type | taxtype | YES | STCG/LTCG classification |
| optimization_run_id | UUID | YES | FK to optimization_runs |
| created_at | TIMESTAMPTZ | NO | Creation time |

**Indexes:**
- `ix_trades_portfolio_id` (portfolio_id)
- `ix_trades_security_id` (security_id)
- `ix_trades_trade_date` (trade_date)

---

### tax_lots

Tax lot tracking for FIFO/specific identification.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| id | UUID | NO | Primary key |
| portfolio_id | UUID | NO | FK to portfolios |
| security_id | UUID | NO | FK to securities |
| purchase_date | DATE | NO | Acquisition date |
| purchase_price | DECIMAL(14,4) | NO | Purchase price per unit |
| quantity | DECIMAL(18,4) | NO | Original quantity |
| remaining_quantity | DECIMAL(18,4) | NO | Unsold quantity |
| cost_basis | DECIMAL(18,4) | NO | Total cost basis |
| cost_per_unit | DECIMAL(14,4) | NO | Cost per unit |
| fmv_grandfathering | DECIMAL(14,4) | YES | FMV on Jan 31, 2018 |
| source_trade_id | UUID | YES | FK to trades |
| source_corporate_action_id | UUID | YES | FK to corporate_actions |
| is_closed | BOOLEAN | NO | Fully sold flag |
| closed_date | DATE | YES | Date lot was closed |
| created_at | TIMESTAMPTZ | NO | Creation time |

**Indexes:**
- `ix_tax_lots_portfolio_id` (portfolio_id)
- `ix_tax_lots_security_id` (security_id)
- `ix_tax_lots_purchase_date` (purchase_date)
- `ix_tax_lots_open` (portfolio_id, security_id, is_closed)

**Constraints:**
- `check_remaining_qty_positive`: remaining_quantity >= 0
- `check_remaining_lte_quantity`: remaining_quantity <= quantity

---

### optimization_runs

Portfolio optimization execution history.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| id | UUID | NO | Primary key |
| portfolio_id | UUID | NO | FK to portfolios |
| risk_aversion | DECIMAL(6,2) | NO | Risk aversion parameter |
| tax_awareness | BOOLEAN | NO | Consider tax impact |
| constraints | JSONB | NO | Constraints used |
| bond_dimension | INTEGER | NO | MPS bond dimension |
| num_sweeps | INTEGER | NO | DMRG sweeps performed |
| convergence_achieved | BOOLEAN | NO | Algorithm converged |
| truncation_error | DECIMAL(12,10) | YES | MPS truncation error |
| expected_return | DECIMAL(10,6) | NO | Expected portfolio return |
| expected_volatility | DECIMAL(10,6) | NO | Expected volatility |
| sharpe_ratio | DECIMAL(8,4) | NO | Sharpe ratio |
| cvar_95 | DECIMAL(10,6) | YES | 95% Conditional VaR |
| estimated_tax_cost | DECIMAL(18,4) | YES | Tax cost of rebalance |
| recommended_weights | JSONB | NO | Output weights |
| status | VARCHAR(20) | NO | running/completed/failed |
| error_message | TEXT | YES | Error if failed |
| started_at | TIMESTAMPTZ | NO | Start time |
| completed_at | TIMESTAMPTZ | YES | Completion time |
| duration_seconds | DECIMAL(10,3) | YES | Execution duration |
| created_at | TIMESTAMPTZ | NO | Creation time |

**recommended_weights JSONB Example:**
```json
{
  "RELIANCE.NS": 0.12,
  "TCS.NS": 0.10,
  "HDFCBANK.NS": 0.08,
  ...
}
```

---

### corporate_actions

Corporate action events affecting securities.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| id | UUID | NO | Primary key |
| security_id | UUID | NO | FK to securities |
| action_type | corporateactiontype | NO | Type of action |
| ex_date | DATE | NO | Ex-date |
| record_date | DATE | YES | Record date |
| details | JSONB | NO | Action-specific details |
| adjustment_factor | DECIMAL(10,6) | NO | Price adjustment factor |
| is_processed | BOOLEAN | NO | Processing completed |
| created_at | TIMESTAMPTZ | NO | Creation time |

**details JSONB Examples:**
```json
// Dividend
{"dividend_per_share": 5.0, "dividend_type": "final"}

// Split
{"old_face_value": 10, "new_face_value": 2, "ratio": "5:1"}

// Bonus
{"ratio": "1:2", "bonus_shares_per_existing": 0.5}
```

---

### audit_logs

Audit trail for compliance and debugging.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| id | UUID | NO | Primary key |
| user_id | UUID | YES | FK to users |
| action | VARCHAR(100) | NO | Action performed |
| entity_type | VARCHAR(50) | NO | Affected entity type |
| entity_id | VARCHAR(50) | YES | Affected entity ID |
| ip_address | VARCHAR(45) | YES | Client IP address |
| user_agent | TEXT | YES | Browser user agent |
| correlation_id | VARCHAR(50) | YES | Request correlation ID |
| old_value | JSONB | YES | Previous state |
| new_value | JSONB | YES | New state |
| status | VARCHAR(20) | NO | success/failure |
| error_message | TEXT | YES | Error details |
| created_at | TIMESTAMPTZ | NO | Event timestamp |

**Indexes:**
- `ix_audit_logs_user_action` (user_id, action)
- `ix_audit_logs_entity` (entity_type, entity_id)
- `ix_audit_logs_created_at` (created_at)

---

## Time-Series Tables (Hypertables)

### prices

Historical OHLCV price data.

| Column | Type | Description |
|--------|------|-------------|
| security_id | UUID | FK to securities (PK) |
| date | DATE | Trading date (PK) |
| open | DECIMAL(14,4) | Opening price |
| high | DECIMAL(14,4) | Day's high |
| low | DECIMAL(14,4) | Day's low |
| close | DECIMAL(14,4) | Closing price |
| volume | BIGINT | Trading volume |
| adj_close | DECIMAL(14,4) | Adjusted close |
| nav | DECIMAL(14,4) | NAV for mutual funds |
| is_trading_day | BOOLEAN | Market was open |
| is_circuit_breaker | BOOLEAN | Circuit breaker hit |

**Hypertable Config:**
- Chunk interval: 1 month
- Compression: Enabled after 30 days
- Retention: 5 years

---

### fii_dii_flows

Foreign and Domestic institutional investor flows.

| Column | Type | Description |
|--------|------|-------------|
| date | DATE | Trading date (PK) |
| fii_buy_value | DECIMAL(18,2) | FII gross purchases |
| fii_sell_value | DECIMAL(18,2) | FII gross sales |
| fii_net_value | DECIMAL(18,2) | FII net flow |
| dii_buy_value | DECIMAL(18,2) | DII gross purchases |
| dii_sell_value | DECIMAL(18,2) | DII gross sales |
| dii_net_value | DECIMAL(18,2) | DII net flow |
| fii_cash_net | DECIMAL(18,2) | FII cash segment |
| fii_derivatives_net | DECIMAL(18,2) | FII derivatives |
| created_at | TIMESTAMPTZ | Ingestion time |

---

### market_regime_states

Hidden Markov Model regime classifications.

| Column | Type | Description |
|--------|------|-------------|
| date | DATE | Date (PK) |
| regime | marketregime | Detected regime |
| regime_probabilities | JSONB | Probability distribution |
| features | JSONB | Input features used |
| created_at | TIMESTAMPTZ | Calculation time |

---

### factor_returns

Daily factor return series.

| Column | Type | Description |
|--------|------|-------------|
| date | DATE | Trading date (PK) |
| market | DECIMAL(10,6) | Market factor return |
| size | DECIMAL(10,6) | Size factor (SMB) |
| value | DECIMAL(10,6) | Value factor (HML) |
| momentum | DECIMAL(10,6) | Momentum factor |
| quality | DECIMAL(10,6) | Quality factor |
| low_vol | DECIMAL(10,6) | Low volatility factor |
| fii_ownership | DECIMAL(10,6) | FII ownership factor |
| promoter | DECIMAL(10,6) | Promoter holding factor |
| psu | DECIMAL(10,6) | PSU factor |
| liquidity | DECIMAL(10,6) | Liquidity factor |
| export | DECIMAL(10,6) | Export exposure factor |
| created_at | TIMESTAMPTZ | Calculation time |

---

## Indexes

### Performance Indexes (from migration 002)

```sql
-- User lookups
CREATE INDEX ix_users_email ON users(email);
CREATE INDEX ix_users_active ON users(is_active) WHERE is_active = true;

-- Portfolio queries
CREATE INDEX ix_portfolios_user_active ON portfolios(user_id, is_active);
CREATE INDEX ix_holdings_portfolio_id ON holdings(portfolio_id);
CREATE INDEX ix_holdings_security_id ON holdings(security_id);

-- Trade analysis
CREATE INDEX ix_trades_portfolio_date ON trades(portfolio_id, trade_date DESC);
CREATE INDEX ix_trades_status ON trades(status) WHERE status != 'filled';

-- Tax lot queries
CREATE INDEX ix_tax_lots_open_positions ON tax_lots(portfolio_id, security_id)
  WHERE is_closed = false;
CREATE INDEX ix_tax_lots_purchase_date ON tax_lots(purchase_date);

-- Security lookups
CREATE INDEX ix_securities_search ON securities
  USING GIN (to_tsvector('english', name || ' ' || symbol));

-- Time-series (automatic with hypertables)
CREATE INDEX ix_prices_security_date ON prices(security_id, date DESC);
```

---

## Data Retention

### Retention Policies

| Table | Retention | Archive Strategy |
|-------|-----------|------------------|
| prices | 5 years | Compress after 30 days |
| trades | 7 years | Required for tax |
| tax_lots | 7 years | Required for tax |
| audit_logs | 2 years | Archive to cold storage |
| fii_dii_flows | 5 years | Compress after 30 days |
| factor_returns | 5 years | Compress after 30 days |

### Compression Policies

```sql
-- Enable compression on prices
ALTER TABLE prices SET (
  timescaledb.compress,
  timescaledb.compress_segmentby = 'security_id'
);

-- Compress chunks older than 30 days
SELECT add_compression_policy('prices', INTERVAL '30 days');
```

---

## Common Queries

### Get Portfolio Holdings with Current Prices

```sql
SELECT
  h.id,
  s.symbol,
  s.name,
  h.quantity,
  h.average_cost,
  p.close AS current_price,
  (p.close * h.quantity) AS market_value,
  ((p.close - h.average_cost) / h.average_cost * 100) AS gain_pct
FROM holdings h
JOIN securities s ON h.security_id = s.id
LEFT JOIN LATERAL (
  SELECT close
  FROM prices
  WHERE security_id = h.security_id
  ORDER BY date DESC
  LIMIT 1
) p ON true
WHERE h.portfolio_id = $1
ORDER BY market_value DESC;
```

### Get Tax Lots for Harvesting

```sql
SELECT
  tl.id,
  s.symbol,
  tl.purchase_date,
  tl.remaining_quantity,
  tl.cost_per_unit,
  p.close AS current_price,
  (p.close - tl.cost_per_unit) * tl.remaining_quantity AS unrealized_gain,
  CASE
    WHEN tl.purchase_date < CURRENT_DATE - INTERVAL '12 months' THEN 'LTCG'
    ELSE 'STCG'
  END AS tax_type
FROM tax_lots tl
JOIN securities s ON tl.security_id = s.id
LEFT JOIN LATERAL (
  SELECT close FROM prices WHERE security_id = tl.security_id ORDER BY date DESC LIMIT 1
) p ON true
WHERE tl.portfolio_id = $1
  AND tl.is_closed = false
  AND (p.close - tl.cost_per_unit) * tl.remaining_quantity < 0
ORDER BY unrealized_gain ASC;
```

### Get Performance Time Series

```sql
SELECT
  date,
  SUM(h.quantity * p.close) AS portfolio_value
FROM prices p
JOIN holdings h ON h.security_id = p.security_id
WHERE h.portfolio_id = $1
  AND p.date >= $2
  AND p.date <= $3
GROUP BY date
ORDER BY date;
```

### Get Factor Exposures for Portfolio

```sql
SELECT
  s.symbol,
  fe.market_beta,
  fe.size_beta,
  fe.value_beta,
  fe.momentum_beta,
  h.current_weight,
  h.current_weight * fe.market_beta AS weighted_market_beta
FROM holdings h
JOIN securities s ON h.security_id = s.id
JOIN factor_exposures fe ON fe.security_id = s.id
WHERE h.portfolio_id = $1
  AND fe.as_of_date = (
    SELECT MAX(as_of_date) FROM factor_exposures WHERE security_id = s.id
  )
ORDER BY h.current_weight DESC;
```

---

*Last Updated: 2024-01-20*
