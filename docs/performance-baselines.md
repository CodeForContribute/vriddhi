# Tensor Portfolio - Performance Baselines

This document defines the performance baselines, SLOs (Service Level Objectives), and benchmarking procedures for the Tensor Portfolio platform.

## Table of Contents

1. [Performance Targets](#performance-targets)
2. [API Response Time Baselines](#api-response-time-baselines)
3. [Throughput Requirements](#throughput-requirements)
4. [Resource Utilization Limits](#resource-utilization-limits)
5. [Load Testing Procedures](#load-testing-procedures)
6. [Monitoring and Alerting](#monitoring-and-alerting)
7. [Capacity Planning](#capacity-planning)

---

## Performance Targets

### Service Level Objectives (SLOs)

| Metric | Target | Critical Threshold |
|--------|--------|-------------------|
| API Availability | 99.9% | 99.5% |
| P50 Response Time | < 100ms | < 200ms |
| P95 Response Time | < 500ms | < 1000ms |
| P99 Response Time | < 1000ms | < 2000ms |
| Error Rate | < 0.1% | < 1% |
| Optimization Success Rate | > 95% | > 90% |

### Service Level Indicators (SLIs)

- **Availability**: Percentage of successful health checks over time
- **Latency**: HTTP request duration measured at the API gateway
- **Error Rate**: Percentage of 5xx responses
- **Throughput**: Requests per second handled successfully

---

## API Response Time Baselines

### Health & Status Endpoints

| Endpoint | P50 | P95 | P99 | Max |
|----------|-----|-----|-----|-----|
| `GET /health` | 5ms | 20ms | 50ms | 100ms |
| `GET /health/ready` | 20ms | 50ms | 100ms | 200ms |
| `GET /health/live` | 2ms | 10ms | 20ms | 50ms |

### Authentication Endpoints

| Endpoint | P50 | P95 | P99 | Max |
|----------|-----|-----|-----|-----|
| `POST /api/v1/auth/login` | 100ms | 300ms | 500ms | 1000ms |
| `POST /api/v1/auth/refresh` | 50ms | 150ms | 300ms | 500ms |
| `POST /api/v1/auth/logout` | 30ms | 100ms | 200ms | 300ms |

### Portfolio Endpoints

| Endpoint | P50 | P95 | P99 | Max |
|----------|-----|-----|-----|-----|
| `GET /api/v1/portfolio/summary` | 100ms | 400ms | 800ms | 1500ms |
| `GET /api/v1/portfolio/holdings` | 150ms | 500ms | 900ms | 2000ms |
| `GET /api/v1/portfolio/positions/{id}` | 50ms | 150ms | 300ms | 500ms |
| `POST /api/v1/portfolio/rebalance` | 200ms | 800ms | 1500ms | 3000ms |

### Market Data Endpoints

| Endpoint | P50 | P95 | P99 | Max |
|----------|-----|-----|-----|-----|
| `GET /api/v1/market/overview` | 100ms | 300ms | 500ms | 1000ms |
| `GET /api/v1/market/price/{symbol}` | 50ms | 150ms | 300ms | 500ms |
| `GET /api/v1/market/history/{symbol}` | 200ms | 500ms | 800ms | 1500ms |

### Analytics Endpoints

| Endpoint | P50 | P95 | P99 | Max |
|----------|-----|-----|-----|-----|
| `GET /api/v1/analytics/performance` | 300ms | 800ms | 1200ms | 2000ms |
| `GET /api/v1/analytics/risk` | 400ms | 1000ms | 1500ms | 2500ms |
| `GET /api/v1/analytics/attribution` | 500ms | 1200ms | 1800ms | 3000ms |

### Optimization Endpoints (Compute-Intensive)

| Endpoint | P50 | P95 | P99 | Max |
|----------|-----|-----|-----|-----|
| `POST /api/v1/optimization/run` | 1000ms | 3000ms | 5000ms | 10000ms |
| `GET /api/v1/optimization/status/{id}` | 50ms | 150ms | 300ms | 500ms |
| `GET /api/v1/optimization/result/{id}` | 100ms | 300ms | 500ms | 800ms |

### Tax Endpoints

| Endpoint | P50 | P95 | P99 | Max |
|----------|-----|-----|-----|-----|
| `GET /api/v1/tax/lots` | 200ms | 600ms | 1000ms | 2000ms |
| `GET /api/v1/tax/harvest` | 500ms | 1500ms | 2500ms | 5000ms |
| `POST /api/v1/tax/report` | 1000ms | 3000ms | 5000ms | 10000ms |

---

## Throughput Requirements

### Expected Load Patterns

| Time Period | Expected RPS | Peak RPS |
|-------------|--------------|----------|
| Off-peak (night) | 10-20 | 50 |
| Normal hours | 50-100 | 200 |
| Market open/close | 200-300 | 500 |
| Batch processing | 500-1000 | 1500 |

### Per-Endpoint Rate Limits

| Endpoint Category | Rate Limit (per user) | Burst |
|-------------------|----------------------|-------|
| Health checks | Unlimited | Unlimited |
| Authentication | 10/minute | 20 |
| Portfolio read | 60/minute | 100 |
| Portfolio write | 20/minute | 30 |
| Market data | 120/minute | 200 |
| Analytics | 30/minute | 50 |
| Optimization | 5/minute | 10 |
| Tax operations | 10/minute | 20 |

### Concurrent Users

| Environment | Expected | Target Capacity | Max Tested |
|-------------|----------|-----------------|------------|
| Development | 1-5 | 10 | 50 |
| Staging | 10-20 | 50 | 200 |
| Production | 100-500 | 1000 | 2000 |

---

## Resource Utilization Limits

### API Server Resources

| Metric | Normal | Warning | Critical |
|--------|--------|---------|----------|
| CPU Utilization | < 50% | 50-70% | > 70% |
| Memory Usage | < 60% | 60-80% | > 80% |
| Open Connections | < 500 | 500-800 | > 800 |
| Thread Pool | < 70% | 70-85% | > 85% |

### Worker Resources

| Metric | Normal | Warning | Critical |
|--------|--------|---------|----------|
| CPU Utilization | < 70% | 70-85% | > 85% |
| Memory Usage | < 70% | 70-85% | > 85% |
| Queue Length | < 100 | 100-500 | > 500 |
| Task Age | < 30s | 30s-2min | > 2min |

### Database Resources

| Metric | Normal | Warning | Critical |
|--------|--------|---------|----------|
| Connection Pool | < 70% | 70-85% | > 85% |
| Query Time P95 | < 100ms | 100-500ms | > 500ms |
| Active Queries | < 50 | 50-100 | > 100 |
| Replication Lag | < 100ms | 100ms-1s | > 1s |
| Disk Usage | < 70% | 70-85% | > 85% |

### Redis Resources

| Metric | Normal | Warning | Critical |
|--------|--------|---------|----------|
| Memory Usage | < 70% | 70-85% | > 85% |
| Connected Clients | < 500 | 500-800 | > 800 |
| Operations/sec | < 50000 | 50000-80000 | > 80000 |
| Hit Rate | > 90% | 80-90% | < 80% |

---

## Load Testing Procedures

### Test Environments

```
Local:      http://localhost:8000
Staging:    https://staging-api.tensor-portfolio.com
Production: https://api.tensor-portfolio.com (read-only tests)
```

### Running Load Tests

#### Quick Smoke Test

```bash
cd tests/load
./run_tests.sh quick local
```

#### Normal Load Test

```bash
./run_tests.sh normal staging
```

#### Stress Test

```bash
./run_tests.sh stress staging
```

#### Full Test Suite

```bash
./run_tests.sh full staging
```

### Test Scenarios

#### 1. Smoke Test
- **Purpose**: Verify basic functionality
- **Duration**: 1 minute
- **VUs**: 5
- **Success Criteria**: 100% availability, all endpoints responding

#### 2. Load Test
- **Purpose**: Validate performance under expected load
- **Duration**: 15 minutes
- **VUs**: Ramp 0 → 20 → 50 → 0
- **Success Criteria**: P95 < 500ms, Error rate < 1%

#### 3. Stress Test
- **Purpose**: Find breaking points
- **Duration**: 25 minutes
- **VUs**: Ramp 0 → 50 → 100 → 150 → 0
- **Success Criteria**: Graceful degradation, no crashes

#### 4. Spike Test
- **Purpose**: Test sudden traffic bursts
- **Duration**: 5 minutes
- **VUs**: 10 → 200 → 10
- **Success Criteria**: Recovery within 1 minute

#### 5. Soak Test
- **Purpose**: Detect memory leaks, connection leaks
- **Duration**: 2+ hours
- **VUs**: 30 constant
- **Success Criteria**: Stable memory, no degradation

### Interpreting Results

#### Good Results

```
✓ http_req_duration: p(95) < 500ms
✓ http_req_failed: rate < 0.01
✓ portfolio_load_time: p(95) < 800ms
✓ auth_success: rate > 0.95
```

#### Warning Signs

- P95 latency increasing over time (memory leak?)
- Error rate > 1% (capacity issues)
- Connection pool exhaustion warnings
- Database query time increasing

#### Failure Indicators

- 5xx errors > 5%
- Connection timeouts
- OOM kills in logs
- Database connection failures

---

## Monitoring and Alerting

### Key Dashboards

1. **API Overview**: Request rates, latencies, error rates
2. **Infrastructure**: CPU, memory, disk, network
3. **Database**: Queries, connections, replication
4. **Business Metrics**: Optimizations, trades, users

### Alert Rules

#### Critical (Page immediately)

```yaml
- alert: HighErrorRate
  expr: sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m])) > 0.05
  for: 2m
  labels:
    severity: critical

- alert: HighLatency
  expr: histogram_quantile(0.95, http_request_duration_seconds_bucket) > 2
  for: 5m
  labels:
    severity: critical

- alert: ServiceDown
  expr: up == 0
  for: 1m
  labels:
    severity: critical
```

#### Warning (Investigate soon)

```yaml
- alert: ElevatedErrorRate
  expr: sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m])) > 0.01
  for: 5m
  labels:
    severity: warning

- alert: HighCPU
  expr: process_cpu_usage > 0.7
  for: 10m
  labels:
    severity: warning
```

---

## Capacity Planning

### Current Capacity (per node)

| Service | CPU | Memory | Max RPS |
|---------|-----|--------|---------|
| API | 2 cores | 2GB | 500 |
| Worker | 4 cores | 4GB | 50 tasks/min |
| PostgreSQL | 4 cores | 8GB | 5000 queries/sec |
| Redis | 1 core | 1GB | 50000 ops/sec |

### Scaling Triggers

| Metric | Scale Up | Scale Down |
|--------|----------|------------|
| CPU | > 70% for 5m | < 30% for 15m |
| Memory | > 80% | < 40% |
| Request queue | > 100 | < 20 |
| Response time P95 | > 500ms | < 100ms |

### Growth Projections

| Period | Users | Daily Requests | Required Capacity |
|--------|-------|----------------|-------------------|
| Launch | 100 | 10,000 | 1x |
| Month 3 | 500 | 50,000 | 2x |
| Month 6 | 2,000 | 200,000 | 4x |
| Year 1 | 10,000 | 1,000,000 | 10x |

### Scaling Recommendations

1. **Horizontal Scaling**:
   - API: Add replicas at 70% CPU
   - Workers: Add replicas when queue > 100

2. **Vertical Scaling**:
   - Database: Upgrade instance before connection limits

3. **Caching**:
   - Implement read replicas at 5000 users
   - Add CDN for static assets at 1000 users

4. **Database**:
   - Enable read replicas at 500k daily queries
   - Consider sharding at 2M daily queries

---

## Appendix: Benchmark Commands

### API Latency Test

```bash
# Using wrk
wrk -t12 -c100 -d30s http://localhost:8000/health

# Using ab
ab -n 1000 -c 50 http://localhost:8000/health

# Using k6
k6 run --vus 50 --duration 30s tests/load/load_test.js
```

### Database Query Benchmark

```sql
-- Enable timing
\timing on

-- Test portfolio query
EXPLAIN ANALYZE
SELECT * FROM holdings
WHERE user_id = 'test-user'
ORDER BY market_value DESC
LIMIT 100;

-- Test time-series query
EXPLAIN ANALYZE
SELECT time_bucket('1 day', timestamp) as day, avg(close) as avg_close
FROM prices
WHERE symbol = 'RELIANCE.NS'
  AND timestamp > NOW() - INTERVAL '1 year'
GROUP BY day
ORDER BY day;
```

### Redis Benchmark

```bash
redis-benchmark -h localhost -p 6379 -c 50 -n 10000
```

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2024-01-20 | System | Initial baselines |

---

*Last Updated: 2024-01-20*
