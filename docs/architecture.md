# Tensor Portfolio - System Architecture

This document describes the architecture of the Tensor Portfolio platform, a tensor network-based portfolio optimization system designed for Indian investors.

## Table of Contents

1. [Overview](#overview)
2. [High-Level Architecture](#high-level-architecture)
3. [Component Details](#component-details)
4. [Data Flow](#data-flow)
5. [Technology Stack](#technology-stack)
6. [Security Architecture](#security-architecture)
7. [Scalability](#scalability)
8. [Deployment Architecture](#deployment-architecture)

---

## Overview

Tensor Portfolio is a quantitative portfolio management platform that leverages tensor network methods (MPS, MPO, DMRG) for portfolio optimization. The system provides:

- **Portfolio Optimization**: Using tensor network algorithms for efficient optimization
- **Risk Management**: Multi-factor risk models with regime detection
- **Tax Optimization**: FIFO/LIFO tax lot management with harvest opportunities
- **Market Data Integration**: Real-time and historical data from multiple sources
- **Broker Integration**: Trade execution through Indian brokers (Zerodha, Upstox, etc.)

---

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              CLIENTS                                         │
├─────────────────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐    │
│  │   Web App    │  │  Mobile App  │  │   CLI Tool   │  │  API Clients │    │
│  │  (Next.js)   │  │   (Future)   │  │   (Future)   │  │  (REST/WS)   │    │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘    │
└─────────┼─────────────────┼─────────────────┼─────────────────┼────────────┘
          │                 │                 │                 │
          └─────────────────┴────────┬────────┴─────────────────┘
                                     │
┌────────────────────────────────────┼────────────────────────────────────────┐
│                           EDGE LAYER                                         │
├────────────────────────────────────┼────────────────────────────────────────┤
│  ┌─────────────────────────────────┴─────────────────────────────────────┐  │
│  │                     NGINX / Kubernetes Ingress                         │  │
│  │            (SSL Termination, Rate Limiting, Load Balancing)            │  │
│  └─────────────────────────────────┬─────────────────────────────────────┘  │
└────────────────────────────────────┼────────────────────────────────────────┘
                                     │
┌────────────────────────────────────┼────────────────────────────────────────┐
│                         APPLICATION LAYER                                    │
├────────────────────────────────────┼────────────────────────────────────────┤
│  ┌─────────────────────────────────┴─────────────────────────────────────┐  │
│  │                         FastAPI Application                            │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐   │  │
│  │  │    Auth     │  │  Portfolio  │  │   Market    │  │ Optimization│   │  │
│  │  │  Service    │  │   Service   │  │   Service   │  │   Service   │   │  │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘   │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐   │  │
│  │  │    Tax      │  │    Risk     │  │   Broker    │  │  Analytics  │   │  │
│  │  │  Service    │  │   Service   │  │   Service   │  │   Service   │   │  │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘   │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
│                                     │                                        │
│  ┌──────────────────────────────────┴────────────────────────────────────┐  │
│  │                        Celery Workers                                  │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐   │  │
│  │  │ Optimization│  │    Data     │  │   Report    │  │   Broker    │   │  │
│  │  │   Worker    │  │   Worker    │  │   Worker    │  │   Worker    │   │  │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘   │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────┼────────────────────────────────────────┘
                                     │
┌────────────────────────────────────┼────────────────────────────────────────┐
│                           DATA LAYER                                         │
├────────────────────────────────────┼────────────────────────────────────────┤
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐                    │
│  │  PostgreSQL   │  │    Redis      │  │ TimescaleDB   │                    │
│  │  (Primary DB) │  │ (Cache/Queue) │  │ (Time Series) │                    │
│  └───────────────┘  └───────────────┘  └───────────────┘                    │
└─────────────────────────────────────────────────────────────────────────────┘
                                     │
┌────────────────────────────────────┼────────────────────────────────────────┐
│                       EXTERNAL SERVICES                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐  ┌──────────────┐  │
│  │   Zerodha     │  │    Upstox     │  │  Yahoo Fin    │  │    NSE/BSE   │  │
│  │   Kite API    │  │     API       │  │     API       │  │     Data     │  │
│  └───────────────┘  └───────────────┘  └───────────────┘  └──────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Component Details

### Frontend (Next.js)

The frontend is a React-based single-page application built with Next.js 14.

```
frontend/
├── src/
│   ├── app/                    # Next.js App Router pages
│   │   ├── (auth)/            # Authentication pages
│   │   ├── dashboard/         # Main dashboard
│   │   ├── portfolio/         # Portfolio management
│   │   ├── optimization/      # Optimization interface
│   │   └── api/               # API routes (BFF pattern)
│   ├── components/            # Reusable UI components
│   ├── lib/                   # Utilities and API client
│   └── hooks/                 # Custom React hooks
```

**Key Features:**
- Server-side rendering for SEO and performance
- React Query for data fetching and caching
- Recharts for data visualization
- Tailwind CSS for styling
- TypeScript for type safety

### API Server (FastAPI)

The backend API is built with FastAPI, providing REST endpoints and WebSocket support.

```
src/tensor_portfolio/
├── api/
│   ├── main.py               # FastAPI application
│   ├── routes/               # API route handlers
│   │   ├── auth.py          # Authentication endpoints
│   │   ├── portfolio.py     # Portfolio management
│   │   ├── market.py        # Market data
│   │   ├── optimization.py  # Optimization triggers
│   │   ├── tax.py           # Tax operations
│   │   └── analytics.py     # Analytics and reporting
│   ├── middleware/           # Request middleware
│   │   ├── auth.py          # JWT authentication
│   │   ├── rate_limit.py    # Rate limiting
│   │   ├── logging.py       # Request logging
│   │   └── security.py      # Security headers
│   └── deps.py              # Dependency injection
```

**Key Features:**
- Async request handling with uvicorn
- JWT-based authentication with refresh tokens
- OpenAPI documentation (Swagger/ReDoc)
- Request validation with Pydantic
- Rate limiting with Redis backend

### Core Services

#### Portfolio Service
Manages portfolio state, holdings, and positions.

```python
# Key operations
- get_portfolio_summary(user_id) -> PortfolioSummary
- get_holdings(user_id, filters) -> List[Holding]
- update_position(user_id, position) -> Position
- calculate_metrics(portfolio) -> PortfolioMetrics
```

#### Optimization Service
Implements tensor network optimization algorithms.

```
src/tensor_portfolio/core/
├── tensor/
│   ├── mps.py               # Matrix Product State
│   ├── mpo.py               # Matrix Product Operator
│   ├── dmrg.py              # DMRG algorithm
│   └── contraction.py       # Tensor contraction utilities
├── optimization/
│   ├── portfolio_optimizer.py
│   ├── constraints.py
│   └── objectives.py
```

**Optimization Pipeline:**
1. Construct portfolio state as MPS
2. Define objective function as MPO
3. Apply constraints (sector limits, position sizes)
4. Run DMRG optimization
5. Extract optimal weights
6. Generate rebalancing trades

#### Risk Service
Provides risk analytics and regime detection.

```
src/tensor_portfolio/core/risk/
├── factor_model.py          # Multi-factor risk model
├── regime_detector.py       # Market regime classification
├── var_calculator.py        # Value at Risk
└── stress_testing.py        # Scenario analysis
```

#### Tax Service
Manages tax lots and optimization.

```
src/tensor_portfolio/core/tax/
├── tax_lot.py               # Tax lot tracking
├── fifo.py                  # FIFO accounting
├── harvest.py               # Tax loss harvesting
└── indian_tax.py            # India-specific rules
```

### Background Workers (Celery)

Celery workers handle async and scheduled tasks.

```
src/tensor_portfolio/workers/
├── celery_app.py            # Celery configuration
├── tasks/
│   ├── optimization.py      # Optimization tasks
│   ├── data_ingestion.py    # Market data updates
│   ├── reporting.py         # Report generation
│   └── broker_sync.py       # Broker synchronization
```

**Task Types:**
- **Optimization Tasks**: Long-running portfolio optimization
- **Data Tasks**: Market data ingestion, price updates
- **Sync Tasks**: Broker position synchronization
- **Report Tasks**: PDF/Excel report generation

### Data Storage

#### PostgreSQL (Primary Database)

Stores structured application data:
- Users and authentication
- Portfolios and holdings
- Trades and orders
- Tax lots
- Optimization results

#### TimescaleDB (Time Series)

Extension for time-series data:
- Historical prices (OHLCV)
- Portfolio valuations
- Performance metrics
- Risk metrics over time

```sql
-- Hypertable for prices
CREATE TABLE prices (
    symbol VARCHAR(20),
    timestamp TIMESTAMPTZ,
    open DECIMAL, high DECIMAL, low DECIMAL, close DECIMAL,
    volume BIGINT,
    PRIMARY KEY (symbol, timestamp)
);
SELECT create_hypertable('prices', 'timestamp');
```

#### Redis

Multi-purpose caching and messaging:
- Session cache
- API response cache
- Rate limit counters
- Celery message broker
- Real-time pub/sub

---

## Data Flow

### Portfolio Optimization Flow

```
┌──────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐
│  Client  │────▶│   API    │────▶│  Celery  │────▶│  Worker  │
│          │     │  Server  │     │  Queue   │     │          │
└──────────┘     └──────────┘     └──────────┘     └──────────┘
                      │                                  │
                      │                                  ▼
                      │           ┌────────────────────────────┐
                      │           │    Optimization Engine     │
                      │           │  ┌──────┐ ┌──────┐ ┌─────┐ │
                      │           │  │ MPS  │─│ MPO  │─│DMRG │ │
                      │           │  └──────┘ └──────┘ └─────┘ │
                      │           └────────────────────────────┘
                      │                          │
                      ▼                          ▼
                ┌──────────┐               ┌──────────┐
                │  Redis   │◀──────────────│PostgreSQL│
                │ (Status) │               │(Results) │
                └──────────┘               └──────────┘
```

### Market Data Flow

```
┌────────────────┐     ┌────────────────┐     ┌────────────────┐
│  Data Sources  │────▶│  Data Ingestion│────▶│  TimescaleDB   │
│  (Yahoo, NSE)  │     │    Worker      │     │  (Prices)      │
└────────────────┘     └────────────────┘     └────────────────┘
                                                      │
                                                      ▼
                       ┌────────────────┐     ┌────────────────┐
                       │    Analytics   │◀────│   Continuous   │
                       │    Service     │     │   Aggregates   │
                       └────────────────┘     └────────────────┘
```

### Trade Execution Flow

```
┌──────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐
│Optimizer │────▶│  Trade   │────▶│  Broker  │────▶│ Exchange │
│          │     │  Service │     │  Adapter │     │          │
└──────────┘     └──────────┘     └──────────┘     └──────────┘
                      │                │
                      ▼                ▼
                ┌──────────┐     ┌──────────┐
                │  Orders  │     │  Webhook │
                │   (DB)   │◀────│ Callback │
                └──────────┘     └──────────┘
```

---

## Technology Stack

### Backend
| Component | Technology | Version |
|-----------|------------|---------|
| API Framework | FastAPI | 0.109+ |
| Python | Python | 3.11+ |
| Task Queue | Celery | 5.3+ |
| ASGI Server | Uvicorn | 0.27+ |

### Frontend
| Component | Technology | Version |
|-----------|------------|---------|
| Framework | Next.js | 14+ |
| UI Library | React | 18+ |
| Styling | Tailwind CSS | 3.4+ |
| State | React Query | 5+ |
| Charts | Recharts | 2.10+ |

### Data Storage
| Component | Technology | Version |
|-----------|------------|---------|
| Primary DB | PostgreSQL | 15+ |
| Time Series | TimescaleDB | 2.13+ |
| Cache | Redis | 7+ |

### Infrastructure
| Component | Technology | Version |
|-----------|------------|---------|
| Containers | Docker | 24+ |
| Orchestration | Kubernetes | 1.28+ |
| Reverse Proxy | NGINX | 1.25+ |
| Monitoring | Prometheus/Grafana | Latest |

### Scientific Computing
| Component | Technology | Purpose |
|-----------|------------|---------|
| NumPy | 1.26+ | Array operations |
| SciPy | 1.12+ | Optimization |
| Pandas | 2.1+ | Data manipulation |
| Custom Tensor | Internal | MPS/MPO/DMRG |

---

## Security Architecture

### Authentication Flow

```
┌──────────┐     ┌──────────┐     ┌──────────┐
│  Client  │────▶│   API    │────▶│  Redis   │
│          │     │  Server  │     │(Sessions)│
└──────────┘     └──────────┘     └──────────┘
     │                │
     │                ▼
     │          ┌──────────┐
     │          │PostgreSQL│
     │          │ (Users)  │
     │          └──────────┘
     │
     ▼
┌─────────────────────────────────────────┐
│            JWT Token Flow               │
│  1. Login → Access Token + Refresh      │
│  2. API Call → Validate Access Token    │
│  3. Expired → Use Refresh Token         │
│  4. Refresh Expired → Re-authenticate   │
└─────────────────────────────────────────┘
```

### Security Layers

1. **Network Security**
   - TLS 1.3 for all connections
   - Network policies in Kubernetes
   - Private subnets for databases

2. **Application Security**
   - JWT authentication with short-lived tokens
   - Rate limiting per user/IP
   - Input validation with Pydantic
   - SQL injection prevention (SQLAlchemy ORM)
   - XSS prevention (CSP headers)

3. **Data Security**
   - Encryption at rest (database)
   - Encryption in transit (TLS)
   - Sensitive data hashing (bcrypt)
   - Secrets management (environment variables/Vault)

4. **Audit & Compliance**
   - Request logging
   - Audit trail for sensitive operations
   - GDPR data export/deletion

---

## Scalability

### Horizontal Scaling

```
                    ┌─────────────────────┐
                    │   Load Balancer     │
                    └─────────┬───────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        │                     │                     │
   ┌────┴────┐           ┌────┴────┐           ┌────┴────┐
   │  API 1  │           │  API 2  │           │  API 3  │
   └─────────┘           └─────────┘           └─────────┘
        │                     │                     │
        └─────────────────────┼─────────────────────┘
                              │
                    ┌─────────┴─────────┐
                    │                   │
               ┌────┴────┐         ┌────┴────┐
               │ Primary │         │ Replica │
               │   DB    │────────▶│   DB    │
               └─────────┘         └─────────┘
```

### Auto-Scaling Rules

| Service | Min | Max | Scale Up | Scale Down |
|---------|-----|-----|----------|------------|
| API | 3 | 20 | CPU > 70% | CPU < 30% |
| Worker | 2 | 8 | Queue > 100 | Queue < 20 |
| Frontend | 2 | 6 | CPU > 70% | CPU < 30% |

### Caching Strategy

```
Request → Redis Cache → Database
              ↑
              │ Cache Miss
              │
         ┌────┴────┐
         │ Database│
         └────┬────┘
              │
              ▼
         Store in Cache
         (TTL: 5-60 min)
```

**Cache Layers:**
1. **Browser Cache**: Static assets (1 day)
2. **CDN Cache**: Public resources (1 hour)
3. **API Cache**: Response caching (5 minutes)
4. **Query Cache**: Database query results (1 minute)

---

## Deployment Architecture

### Kubernetes Deployment

```
┌─────────────────────────────────────────────────────────────┐
│                    Kubernetes Cluster                        │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────┐    │
│  │                  tensor-portfolio namespace          │    │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐             │    │
│  │  │API Pods │  │Worker   │  │Frontend │             │    │
│  │  │(3-20)   │  │Pods(2-8)│  │Pods(2-6)│             │    │
│  │  └────┬────┘  └────┬────┘  └────┬────┘             │    │
│  │       │            │            │                   │    │
│  │  ┌────┴────────────┴────────────┴────┐             │    │
│  │  │           Services                 │             │    │
│  │  │  api-service  worker-service       │             │    │
│  │  │  frontend-service                  │             │    │
│  │  └───────────────┬───────────────────┘             │    │
│  │                  │                                  │    │
│  │  ┌───────────────┴───────────────────┐             │    │
│  │  │          Ingress Controller        │             │    │
│  │  │     (NGINX with TLS termination)   │             │    │
│  │  └───────────────────────────────────┘             │    │
│  └─────────────────────────────────────────────────────┘    │
│                                                              │
│  ┌─────────────────────────────────────────────────────┐    │
│  │                  Monitoring Stack                    │    │
│  │  Prometheus │ Grafana │ Alertmanager │ Loki         │    │
│  └─────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    Managed Services                          │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │ PostgreSQL  │  │    Redis    │  │  Object     │         │
│  │ (RDS/Cloud  │  │ (Elasticache│  │  Storage    │         │
│  │    SQL)     │  │    /Cloud)  │  │  (S3/GCS)   │         │
│  └─────────────┘  └─────────────┘  └─────────────┘         │
└─────────────────────────────────────────────────────────────┘
```

### Environment Promotion

```
┌──────────┐     ┌──────────┐     ┌──────────┐
│   Dev    │────▶│ Staging  │────▶│Production│
│          │     │          │     │          │
│ feature  │     │  main    │     │  tag     │
│ branches │     │  branch  │     │  v1.x.x  │
└──────────┘     └──────────┘     └──────────┘
     │                │                │
     ▼                ▼                ▼
  Manual          Auto on          Manual
  Deploy          PR merge         Approval
```

---

## Appendix: Key Design Decisions

### Why Tensor Networks?

Traditional portfolio optimization faces the "curse of dimensionality" - the search space grows exponentially with assets. Tensor networks provide:

1. **Efficient representation**: MPS compresses high-dimensional states
2. **Scalable optimization**: DMRG finds optimal solutions iteratively
3. **Constraint handling**: MPO naturally encodes constraints as operators

### Why FastAPI?

- **Performance**: Async support for high concurrency
- **Type Safety**: Pydantic validation catches errors early
- **Documentation**: Auto-generated OpenAPI docs
- **Modern Python**: Takes advantage of Python 3.11+ features

### Why TimescaleDB?

- **Time-series optimized**: Automatic partitioning by time
- **PostgreSQL compatible**: Use existing tools and ORMs
- **Compression**: 90%+ compression for historical data
- **Continuous aggregates**: Pre-computed rollups for fast queries

---

*Last Updated: 2024-01-20*
