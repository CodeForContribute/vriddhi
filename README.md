# Tensor Network Portfolio Optimization Platform

A production-grade portfolio optimization platform for Indian retail investors using tensor network methods (Matrix Product States) as the core mathematical engine.

## Features

- **Tensor Network Optimization**: Advanced portfolio optimization using Matrix Product States (MPS)
- **Tax-Aware Rebalancing**: STCG/LTCG optimization with grandfathering rules for Indian tax laws
- **Indian Market Focus**: NSE/BSE stocks, mutual funds, ETFs with SEBI compliance
- **Risk Analytics**: Factor models, regime detection, stress testing
- **Multi-Broker Support**: Integration with Zerodha, Upstox, Groww

## Tech Stack

### Backend
- **Framework**: FastAPI with async support
- **Database**: PostgreSQL with TimescaleDB extension
- **Cache**: Redis
- **Task Queue**: Celery with Redis broker
- **ML/Optimization**: NumPy, SciPy, scikit-learn, JAX (optional GPU)

### Frontend
- **Framework**: Next.js 14
- **UI**: Radix UI, Tailwind CSS
- **State Management**: Zustand, TanStack Query
- **Charts**: Recharts

## Prerequisites

- Python 3.11+
- Node.js 18+
- PostgreSQL 15+ with TimescaleDB
- Redis 7+
- Docker & Docker Compose (optional)

## Quick Start

### Using Docker (Recommended)

```bash
# Clone and setup environment
cp .env.example .env

# Start all services
docker-compose up -d

# Start with frontend
docker-compose --profile frontend up -d

# Start with dev tools (Flower monitoring)
docker-compose --profile dev up -d
```

### Manual Setup

**Backend:**
```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -e .

# For development dependencies
pip install -e ".[dev]"

# Run database migrations
alembic upgrade head

# Start API server
uvicorn tensor_portfolio.api.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

**Celery Worker (for background jobs):**
```bash
celery -A tensor_portfolio.workers.celery_app worker --loglevel=info
```

## Project Structure

```
tensor-portfolio/
├── src/tensor_portfolio/
│   ├── api/          # FastAPI routes and endpoints
│   ├── core/         # Core tensor network optimization logic
│   ├── data/         # Data fetching and processing
│   ├── execution/    # Trade execution and broker integration
│   ├── risk/         # Risk analytics and factor models
│   ├── tax/          # Indian tax calculations (STCG/LTCG)
│   ├── workers/      # Celery background tasks
│   └── config.py     # Application configuration
├── frontend/         # Next.js frontend application
├── tests/            # Test suite
├── alembic/          # Database migrations
├── scripts/          # Utility scripts
└── docs/             # Documentation
```

## Configuration

Copy `.env.example` to `.env` and configure:

| Variable | Description | Default |
|----------|-------------|---------|
| `DB_HOST` | PostgreSQL host | `localhost` |
| `DB_PORT` | PostgreSQL port | `5432` |
| `REDIS_HOST` | Redis host | `localhost` |
| `JWT_SECRET_KEY` | JWT signing key | (change in production) |
| `TENSOR_DEFAULT_BOND_DIM` | MPS bond dimension | `32` |
| `TAX_EQUITY_STCG_RATE` | Short-term capital gains rate | `0.15` |
| `TAX_EQUITY_LTCG_RATE` | Long-term capital gains rate | `0.10` |

## Development

```bash
# Run tests
pytest

# Run with coverage
pytest --cov=tensor_portfolio

# Type checking
mypy src/tensor_portfolio

# Linting
ruff check src/
black src/
```

## API Documentation

Once the server is running, access:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Services (Docker)

| Service | Port | Description |
|---------|------|-------------|
| API | 8000 | FastAPI backend |
| Frontend | 3000 | Next.js frontend |
| PostgreSQL | 5432 | Database |
| Redis | 6379 | Cache & message broker |
| Flower | 5555 | Celery monitoring (dev only) |

## License

MIT
