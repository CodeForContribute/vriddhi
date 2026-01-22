# Tensor Portfolio - Implementation Todo List

## Project Overview

**Project:** Tensor Network Portfolio Optimization Platform
**Purpose:** Production-grade portfolio optimization for Indian retail investors using tensor network methods (MPS/DMRG)
**Status:** Alpha (v0.1.0) - ~75-80% complete for core functionality

---

## Technology Stack

### Backend
- FastAPI (async) with Uvicorn
- PostgreSQL 15+ with TimescaleDB
- Redis (Celery broker + cache)
- Celery for background tasks
- NumPy, SciPy, JAX (GPU optional)
- hmmlearn (Hidden Markov Models)

### Frontend
- Next.js 14 (App Router)
- Radix UI + Tailwind CSS
- Zustand + TanStack Query
- Recharts

### Mobile
- Android: Kotlin (Jetpack Compose, Room, Retrofit)
- iOS: Swift (SwiftUI, Combine, CoreData)

### Infrastructure
- Docker & Docker Compose
- Kubernetes (k8s/)
- Prometheus, Grafana, Loki monitoring
- Nginx reverse proxy

---

## Implementation Status

### Core Features (Implemented)
- [x] Matrix Product State (MPS) optimization
- [x] DMRG optimizer with two-site optimization
- [x] JWT authentication & OAuth2
- [x] Portfolio CRUD operations
- [x] Broker integrations (Zerodha, Upstox, Groww)
- [x] Tax lot tracking (FIFO, STCG/LTCG, grandfathering)
- [x] Risk analytics (regime detection, factor models, stress testing)
- [x] Market data ingestion (Yahoo, NSE, AMFI)
- [x] Frontend dashboard, holdings, optimization UI
- [x] Mobile apps scaffolded (iOS/Android)

---

## Priority 1: Critical Issues (COMPLETED)

### 1.1 Health Check Implementation ✅
- **File:** `src/tensor_portfolio/api/main.py`
- **Status:** COMPLETED
- **Implementation:**
  - [x] Implemented actual PostgreSQL connection check using `SELECT 1`
  - [x] Implemented Redis connectivity verification using `ping()`
  - [x] Returns proper degraded status when services are down
  - [x] Logs warnings when health checks fail

### 1.2 Mobile Trade Execution - Real Prices ✅
- **File:** `src/tensor_portfolio/api/routes/mobile.py`
- **Status:** COMPLETED
- **Implementation:**
  - [x] Fetches market price from database (latest Price record)
  - [x] Falls back to broker API if database price not available
  - [x] Calculates actual tax impact using FIFO from TaxLot records
  - [x] Handles STCG/LTCG classification based on holding period
  - [x] Returns error if price cannot be determined

### 1.3 Sync Service Database Persistence ✅
- **File:** `src/tensor_portfolio/services/sync_service.py`
- **Status:** COMPLETED
- **Implementation:**
  - [x] Replaced mock data with actual database queries for holdings
  - [x] Implemented `_persist_price()` method for database storage
  - [x] Uses upsert to handle duplicate dates gracefully
  - [x] Falls back to mock data gracefully when DB unavailable

---

## Priority 2: High-Priority Features

### 2.1 DMRG Truncation Error Calculation
- **File:** `src/tensor_portfolio/core/dmrg_optimizer.py` (Line ~336)
- **Issue:** `truncation_error=0.0` hardcoded, not computed from MPS
- **Tasks:**
  - [ ] Implement proper truncation error calculation from MPS state
  - [ ] Track cumulative truncation error during optimization
  - [ ] Add truncation error thresholds for convergence

### 2.2 Broker Adapter Completions

#### Groww Adapter (`execution/adapters/groww.py`)
- [ ] `authenticate()` - Line 113 (requires official API or workaround)
- [ ] `refresh_token()` - Line 123
- [ ] `modify_order()` - Line 394
- [ ] `cancel_order()` - Line 405

#### Zerodha Adapter (`execution/adapters/zerodha.py`)
- [ ] `get_market_hours()` - Line 209

#### AMFI Client (`data/amfi_client.py`)
- [ ] `fetch_historical_navs()` - Historical NAV retrieval

### 2.3 Broker CSV Parsers
- **File:** `src/tensor_portfolio/services/import_service.py`
- **Tasks:**
  - [ ] Implement Angel One CSV parser
  - [ ] Implement ICICI Direct CSV parser
  - [ ] Implement HDFC Securities CSV parser
  - [ ] Implement Kotak Securities CSV parser
  - [ ] Add parser auto-detection based on file format

### 2.4 Integration Test Suite
- **File:** `tests/integration/test_api_endpoints.py`
- **Tasks:**
  - [ ] Set up test database fixtures
  - [ ] Implement actual database integration tests
  - [ ] Add broker adapter integration tests
  - [ ] Test sync service with real database
  - [ ] Test import service with sample files
  - [ ] Test optimization worker end-to-end

---

## Priority 3: Medium-Priority Features

### 3.1 Report Generation Service
- [ ] Implement tax report PDF generation
- [ ] Implement performance report generation
- [ ] Implement factor exposure reports
- [ ] Add scheduled report delivery (email/notification)
- [ ] Create report template system

### 3.2 Email/SMS Notification Services
- [ ] Complete email service integration
- [ ] Implement email templates for tax summaries
- [ ] Add SMS alert service for portfolio changes
- [ ] Integrate with notification preferences

### 3.3 Real-time WebSocket Support
- [ ] Implement WebSocket endpoint for live prices
- [ ] Add order execution streaming
- [ ] Real-time portfolio value updates
- [ ] Push notifications via WebSocket

### 3.4 Risk Analytics Placeholders
- **File:** `src/tensor_portfolio/api/routes/risk.py` (Lines 369, 526, 527)
- [ ] Replace placeholder metrics with actual calculations
- [ ] Implement sector_dispersion calculation (regime_detector.py:635)

### 3.5 Database Migrations
- [ ] Add migration for market regime models
- [ ] Add migration for updated holdings schema
- [ ] Implement TimescaleDB hypertable setup in migrations
- [ ] Add migration for notification preferences

---

## Priority 4: Mobile App Completion

### iOS (`ios/`)
- [ ] Implement certificate pinning with production hashes (`APIClient.swift`)
- [ ] Complete forgot password flow (`AuthFlowView.swift`)
- [ ] Implement biometric authentication
- [ ] Complete portfolio widget (`PortfolioWidget`)
- [ ] Add offline mode support

### Android (`android/`)
- [ ] Review and complete any stub implementations
- [ ] Add biometric authentication
- [ ] Implement home screen widget
- [ ] Add offline mode with sync

---

## Priority 5: Infrastructure & DevOps

### Kubernetes Production Setup
- [ ] Create production overlay for k8s/base/
- [ ] Configure horizontal pod autoscaling
- [ ] Set up service mesh (Istio/Linkerd)
- [ ] Implement proper secrets management
- [ ] Add PodDisruptionBudgets

### Scaling & Performance
- [ ] Configure multi-worker Celery deployment
- [ ] Implement connection pooling optimization
- [ ] Add caching layer for frequently accessed data
- [ ] Set up CDN for frontend assets

### CI/CD
- [ ] Add E2E test pipeline
- [ ] Implement blue-green deployments
- [ ] Add security scanning (SAST/DAST)
- [ ] Implement rollback automation

---

## Priority 6: Future Enhancements

### CLI Tool
- [ ] Command-line portfolio management
- [ ] Batch operations support
- [ ] Script automation capabilities

### Advanced Analytics
- [ ] Historical performance tracking dashboard
- [ ] Attribution analysis module
- [ ] Benchmark comparison tools
- [ ] Portfolio scenario analysis

### Batch Optimization
- [ ] Multi-portfolio parallel optimization
- [ ] Portfolio comparison analysis
- [ ] What-if scenario simulations

---

## Test Coverage Needed

### Unit Tests (Expand)
- [ ] Sync service tests
- [ ] Import service tests
- [ ] Optimization worker tests
- [ ] Mobile API endpoint tests

### Integration Tests (Create)
- [ ] Full API flow with database
- [ ] Broker adapter with mock servers
- [ ] Tax calculation accuracy tests
- [ ] Optimization convergence tests

### E2E Tests
- [ ] Update Playwright tests for frontend
- [ ] Add mobile app E2E tests
- [ ] Full user journey tests

---

## Security Hardening

- [ ] Complete iOS certificate pinning implementation
- [ ] Add API input validation review
- [ ] Implement request signing for sensitive operations
- [ ] Add audit logging for all financial operations
- [ ] Penetration testing before production

---

## Documentation Needed

- [ ] API documentation (OpenAPI/Swagger complete but needs examples)
- [ ] Deployment runbook
- [ ] Troubleshooting guide
- [ ] Developer onboarding guide
- [ ] Architecture decision records (ADRs)

---

## Known Limitations

1. **Groww Broker:** No official API - limited to CSV import and paper trading
2. **Real-time Data:** Only periodic syncs, no true real-time streaming yet
3. **Mobile:** Biometric auth and offline mode not implemented
4. **Scale:** Single Celery worker configured; no auto-scaling in k8s
5. **Reports:** Generation exists but delivery mechanisms not complete

---

## File Quick Reference

| File | Status | Notes |
|------|--------|-------|
| `core/mps.py` | Complete | MPS implementation |
| `core/dmrg_optimizer.py` | 1 TODO | Truncation error calculation |
| `api/main.py` | 1 TODO | Health check implementation |
| `api/routes/mobile.py` | 2 TODOs | Trade execution placeholders |
| `services/sync_service.py` | 1 TODO | Database persistence |
| `data/models.py` | Complete | 880-line schema |
| `tax/*` | Complete | All tax features working |

---

*Last Updated: 2026-01-22*

---

## Changelog

### 2026-01-22 - Critical Issues Fixed
- **main.py**: Implemented actual database and Redis health checks in `/ready` endpoint
- **mobile.py**: Added real price fetching from DB/broker and FIFO-based tax impact calculation
- **sync_service.py**: Implemented database queries for holdings and price persistence
