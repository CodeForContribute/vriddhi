# Vriddhi - Troubleshooting Guide

This guide helps diagnose and resolve common issues with the Vriddhi platform.

## Table of Contents

1. [Quick Diagnostics](#quick-diagnostics)
2. [Common Issues](#common-issues)
3. [API Issues](#api-issues)
4. [Database Issues](#database-issues)
5. [Worker Issues](#worker-issues)
6. [Frontend Issues](#frontend-issues)
7. [Performance Issues](#performance-issues)
8. [Authentication Issues](#authentication-issues)
9. [Log Analysis](#log-analysis)
10. [Escalation Procedures](#escalation-procedures)

---

## Quick Diagnostics

### Health Check Commands

```bash
# API health
curl -s http://localhost:8000/health | jq .

# Ready check (all dependencies)
curl -s http://localhost:8000/health/ready | jq .

# Database connectivity
docker compose exec db psql -U tensor_user -d vriddhi -c "SELECT 1;"

# Redis connectivity
docker compose exec redis redis-cli ping

# Worker status
docker compose exec worker celery -A vriddhi.workers.celery_app inspect active
```

### Kubernetes Quick Checks

```bash
# Pod status
kubectl get pods -n vriddhi

# Recent events
kubectl get events -n vriddhi --sort-by='.lastTimestamp' | tail -20

# Resource usage
kubectl top pods -n vriddhi

# Check logs for errors
kubectl logs -l app.kubernetes.io/component=api -n vriddhi --tail=100 | grep -i error
```

---

## Common Issues

### Issue: Service Unavailable (503)

**Symptoms:**
- Users see "Service Unavailable" error
- Health checks failing
- Load balancer returning 503

**Diagnosis:**

```bash
# Check pod status
kubectl get pods -n vriddhi

# Look for crash loops
kubectl get pods -n vriddhi | grep -E "CrashLoop|Error"

# Check recent events
kubectl get events -n vriddhi --field-selector type=Warning
```

**Common Causes & Solutions:**

1. **Pods not ready**
   ```bash
   # Check why pods aren't ready
   kubectl describe pod <pod-name> -n vriddhi

   # Look at readiness probe failures
   kubectl logs <pod-name> -n vriddhi | grep -i "readiness"
   ```

2. **Resource limits exceeded**
   ```bash
   # Check resource usage
   kubectl top pods -n vriddhi

   # Increase limits if needed
   kubectl patch deployment api -n vriddhi -p \
     '{"spec":{"template":{"spec":{"containers":[{"name":"api","resources":{"limits":{"memory":"4Gi"}}}]}}}}'
   ```

3. **Database connection issues**
   - See [Database Issues](#database-issues) section

---

### Issue: Slow Response Times

**Symptoms:**
- API latency > 500ms
- Users reporting slow page loads
- Timeouts in logs

**Diagnosis:**

```bash
# Check response times
curl -w "@curl-format.txt" -o /dev/null -s https://api.vriddhi.com/health

# Check database query times
kubectl exec -it deploy/api -n vriddhi -- python -c "
from vriddhi.database import engine
import time
start = time.time()
with engine.connect() as conn:
    conn.execute('SELECT 1')
print(f'DB latency: {(time.time()-start)*1000:.2f}ms')
"

# Check Redis latency
kubectl exec -it deploy/redis -n vriddhi -- redis-cli --latency
```

**Solutions:**

1. **Scale horizontally**
   ```bash
   kubectl scale deployment/api --replicas=8 -n vriddhi
   ```

2. **Check slow queries**
   ```sql
   -- Find slow queries
   SELECT query, calls, mean_time, total_time
   FROM pg_stat_statements
   ORDER BY mean_time DESC
   LIMIT 10;
   ```

3. **Clear Redis cache**
   ```bash
   kubectl exec -it deploy/redis -n vriddhi -- redis-cli FLUSHDB
   ```

---

### Issue: High Error Rate

**Symptoms:**
- Error rate > 1%
- Alerts firing
- Users reporting failures

**Diagnosis:**

```bash
# Check error logs
kubectl logs -l app.kubernetes.io/component=api -n vriddhi \
  --since=10m | grep -i error | sort | uniq -c | sort -rn | head -20

# Check Sentry for grouped errors
# Visit: https://sentry.io/organizations/vriddhi/issues/

# Check HTTP status codes
kubectl logs -l app.kubernetes.io/component=api -n vriddhi \
  --since=10m | grep -oE 'status_code=[0-9]+' | sort | uniq -c
```

**Common Error Types:**

| Error | Cause | Solution |
|-------|-------|----------|
| 500 Internal Server Error | Application bug | Check logs, rollback if needed |
| 502 Bad Gateway | Backend crashed | Restart pods |
| 503 Service Unavailable | No healthy backends | Check pod health |
| 504 Gateway Timeout | Slow backend | Increase timeout, scale up |
| 429 Too Many Requests | Rate limited | Check rate limit config |

---

## API Issues

### Issue: Authentication Failures

**Symptoms:**
- Users can't log in
- "Invalid token" errors
- Session timeouts

**Diagnosis:**

```bash
# Check auth logs
kubectl logs -l app.kubernetes.io/component=api -n vriddhi \
  | grep -i "auth\|token\|jwt"

# Verify JWT secret is set
kubectl get secret vriddhi-secrets -n vriddhi -o jsonpath='{.data.JWT_SECRET_KEY}' | base64 -d | wc -c
# Should be > 32 characters

# Test token validation
curl -X POST https://api.vriddhi.com/api/v1/auth/verify \
  -H "Authorization: Bearer <token>"
```

**Solutions:**

1. **JWT secret mismatch between pods**
   ```bash
   # Ensure all pods have same secret
   kubectl rollout restart deployment/api -n vriddhi
   ```

2. **Token expiration too short**
   ```bash
   # Check token lifetime in config
   kubectl get configmap vriddhi-config -n vriddhi -o yaml | grep JWT
   ```

3. **Clock skew between services**
   ```bash
   # Check system time on pods
   kubectl exec -it deploy/api -n vriddhi -- date
   ```

---

### Issue: Rate Limiting Errors (429)

**Symptoms:**
- Users getting "Too Many Requests"
- Legitimate requests blocked
- API clients failing

**Diagnosis:**

```bash
# Check rate limit headers
curl -I https://api.vriddhi.com/api/v1/portfolio/summary \
  -H "Authorization: Bearer <token>"

# Check Redis rate limit keys
kubectl exec -it deploy/redis -n vriddhi -- redis-cli KEYS "rate_limit:*" | head -20
```

**Solutions:**

1. **Increase rate limits for specific endpoints**
   ```python
   # In rate_limit.py
   RATE_LIMITS = {
       "/api/v1/portfolio/summary": "100/minute",  # Increase from default
   }
   ```

2. **Whitelist specific IPs**
   ```python
   RATE_LIMIT_WHITELIST = ["10.0.0.0/8", "192.168.1.100"]
   ```

3. **Clear rate limit counters**
   ```bash
   kubectl exec -it deploy/redis -n vriddhi -- \
     redis-cli KEYS "rate_limit:*" | xargs redis-cli DEL
   ```

---

### Issue: CORS Errors

**Symptoms:**
- Browser console shows CORS errors
- API calls from frontend failing
- "Access-Control-Allow-Origin" missing

**Diagnosis:**

```bash
# Check CORS headers
curl -I -X OPTIONS https://api.vriddhi.com/api/v1/health \
  -H "Origin: https://vriddhi.com" \
  -H "Access-Control-Request-Method: GET"

# Look for:
# Access-Control-Allow-Origin: https://vriddhi.com
# Access-Control-Allow-Methods: GET, POST, PUT, DELETE
```

**Solutions:**

1. **Update allowed origins**
   ```python
   # In config.py or environment
   CORS_ORIGINS = [
       "https://vriddhi.com",
       "https://www.vriddhi.com",
   ]
   ```

2. **Check ingress CORS configuration**
   ```yaml
   # In ingress.yaml
   annotations:
     nginx.ingress.kubernetes.io/enable-cors: "true"
     nginx.ingress.kubernetes.io/cors-allow-origin: "https://vriddhi.com"
   ```

---

## Database Issues

### Issue: Connection Pool Exhausted

**Symptoms:**
- "too many connections" errors
- Queries timing out
- New connections failing

**Diagnosis:**

```bash
# Check current connections
kubectl exec -it deploy/db -n vriddhi -- \
  psql -U tensor_user -d vriddhi -c \
  "SELECT count(*) FROM pg_stat_activity WHERE datname = 'vriddhi';"

# Check connection by state
kubectl exec -it deploy/db -n vriddhi -- \
  psql -U tensor_user -d vriddhi -c \
  "SELECT state, count(*) FROM pg_stat_activity WHERE datname = 'vriddhi' GROUP BY state;"

# Check max connections
kubectl exec -it deploy/db -n vriddhi -- \
  psql -U tensor_user -d vriddhi -c "SHOW max_connections;"
```

**Solutions:**

1. **Kill idle connections**
   ```sql
   SELECT pg_terminate_backend(pid)
   FROM pg_stat_activity
   WHERE datname = 'vriddhi'
     AND state = 'idle'
     AND state_change < NOW() - INTERVAL '10 minutes';
   ```

2. **Increase max connections**
   ```bash
   # Update PostgreSQL config
   kubectl exec -it deploy/db -n vriddhi -- \
     psql -U tensor_user -c "ALTER SYSTEM SET max_connections = 300;"

   # Restart database (causes brief downtime)
   kubectl rollout restart statefulset/db -n vriddhi
   ```

3. **Reduce application pool size**
   ```python
   # In config.py
   DATABASE_POOL_SIZE = 10  # Reduce from 20
   DATABASE_MAX_OVERFLOW = 5
   ```

---

### Issue: Slow Queries

**Symptoms:**
- High database CPU
- Queries timing out
- Slow API responses

**Diagnosis:**

```bash
# Find currently running slow queries
kubectl exec -it deploy/db -n vriddhi -- \
  psql -U tensor_user -d vriddhi -c \
  "SELECT pid, now() - query_start AS duration, query
   FROM pg_stat_activity
   WHERE state = 'active' AND query_start < NOW() - INTERVAL '5 seconds'
   ORDER BY duration DESC;"

# Check slow query log
kubectl logs deploy/db -n vriddhi | grep "duration:" | tail -20

# Analyze specific query
kubectl exec -it deploy/db -n vriddhi -- \
  psql -U tensor_user -d vriddhi -c \
  "EXPLAIN ANALYZE SELECT * FROM holdings WHERE portfolio_id = '...';"
```

**Solutions:**

1. **Add missing index**
   ```sql
   CREATE INDEX CONCURRENTLY ix_holdings_portfolio
   ON holdings(portfolio_id);
   ```

2. **Update table statistics**
   ```sql
   ANALYZE holdings;
   ANALYZE trades;
   ANALYZE tax_lots;
   ```

3. **Kill long-running query**
   ```sql
   SELECT pg_terminate_backend(<pid>);
   ```

---

### Issue: Disk Space Full

**Symptoms:**
- "no space left on device" errors
- Database writes failing
- WAL files growing

**Diagnosis:**

```bash
# Check disk usage
kubectl exec -it deploy/db -n vriddhi -- df -h /var/lib/postgresql/data

# Check table sizes
kubectl exec -it deploy/db -n vriddhi -- \
  psql -U tensor_user -d vriddhi -c \
  "SELECT relname, pg_size_pretty(pg_total_relation_size(relid))
   FROM pg_catalog.pg_statio_user_tables
   ORDER BY pg_total_relation_size(relid) DESC
   LIMIT 10;"

# Check WAL size
kubectl exec -it deploy/db -n vriddhi -- \
  du -sh /var/lib/postgresql/data/pg_wal/
```

**Solutions:**

1. **Run VACUUM**
   ```sql
   VACUUM FULL ANALYZE;
   ```

2. **Compress old TimescaleDB chunks**
   ```sql
   SELECT compress_chunk(c) FROM show_chunks('prices', older_than => INTERVAL '30 days') c;
   ```

3. **Drop old data**
   ```sql
   -- Drop old audit logs
   DELETE FROM audit_logs WHERE created_at < NOW() - INTERVAL '2 years';
   ```

4. **Expand disk (cloud)**
   ```bash
   # AWS RDS
   aws rds modify-db-instance --db-instance-identifier vriddhi \
     --allocated-storage 200
   ```

---

## Worker Issues

### Issue: Tasks Stuck in Queue

**Symptoms:**
- Task queue growing
- Jobs not processing
- Workers idle

**Diagnosis:**

```bash
# Check queue length
kubectl exec -it deploy/redis -n vriddhi -- \
  redis-cli LLEN celery

# Check active workers
kubectl exec -it deploy/worker -n vriddhi -- \
  celery -A vriddhi.workers.celery_app inspect active

# Check worker status
kubectl exec -it deploy/worker -n vriddhi -- \
  celery -A vriddhi.workers.celery_app inspect stats
```

**Solutions:**

1. **Restart workers**
   ```bash
   kubectl rollout restart deployment/worker -n vriddhi
   ```

2. **Purge stuck queue**
   ```bash
   kubectl exec -it deploy/worker -n vriddhi -- \
     celery -A vriddhi.workers.celery_app purge
   ```

3. **Scale workers**
   ```bash
   kubectl scale deployment/worker --replicas=6 -n vriddhi
   ```

---

### Issue: Worker OOMKilled

**Symptoms:**
- Workers restarting frequently
- OOMKilled in pod status
- Memory errors in logs

**Diagnosis:**

```bash
# Check pod status
kubectl describe pod -l app.kubernetes.io/component=worker -n vriddhi | grep -A5 "State:"

# Check memory usage
kubectl top pods -l app.kubernetes.io/component=worker -n vriddhi
```

**Solutions:**

1. **Increase memory limits**
   ```yaml
   resources:
     limits:
       memory: 8Gi  # Increase from 4Gi
   ```

2. **Reduce worker concurrency**
   ```bash
   # Set in environment
   CELERY_WORKER_CONCURRENCY=2  # Down from 4
   ```

3. **Optimize memory-heavy tasks**
   - Use streaming for large data
   - Clean up numpy arrays explicitly
   - Use generators instead of lists

---

## Frontend Issues

### Issue: White Screen / JavaScript Errors

**Symptoms:**
- Page shows blank/white
- Console errors
- "ChunkLoadError"

**Diagnosis:**

```bash
# Check frontend pod logs
kubectl logs -l app.kubernetes.io/component=frontend -n vriddhi --tail=100

# Check for build issues
kubectl exec -it deploy/frontend -n vriddhi -- ls -la .next/

# Check nginx logs
kubectl logs -l app.kubernetes.io/component=nginx -n vriddhi | grep -i error
```

**Solutions:**

1. **Clear CDN/browser cache**
   - Users: Hard refresh (Ctrl+Shift+R)
   - CDN: Purge cache in Cloudflare/CloudFront

2. **Rebuild frontend**
   ```bash
   docker compose build --no-cache frontend
   docker compose push frontend
   kubectl rollout restart deployment/frontend -n vriddhi
   ```

3. **Check environment variables**
   ```bash
   kubectl exec -it deploy/frontend -n vriddhi -- env | grep NEXT
   ```

---

### Issue: API Connection Refused

**Symptoms:**
- Frontend can't reach API
- Network errors in console
- "ERR_CONNECTION_REFUSED"

**Diagnosis:**

```bash
# Check API service
kubectl get svc api-service -n vriddhi

# Test internal connectivity
kubectl exec -it deploy/frontend -n vriddhi -- \
  curl -s http://api-service:8000/health

# Check ingress
kubectl describe ingress vriddhi-ingress -n vriddhi
```

**Solutions:**

1. **Check service selector matches pod labels**
   ```bash
   kubectl get pods -l app.kubernetes.io/component=api -n vriddhi --show-labels
   kubectl get svc api-service -n vriddhi -o yaml | grep selector -A5
   ```

2. **Verify network policies**
   ```bash
   kubectl get networkpolicies -n vriddhi
   ```

---

## Performance Issues

### Issue: High CPU Usage

**Diagnosis:**

```bash
# Identify high CPU pods
kubectl top pods -n vriddhi --sort-by=cpu

# Check what's consuming CPU
kubectl exec -it <pod-name> -n vriddhi -- top -bn1 | head -20
```

**Solutions:**

1. **Profile the application**
   ```python
   # Add to debug mode
   import cProfile
   cProfile.run('your_function()')
   ```

2. **Scale horizontally**
   ```bash
   kubectl scale deployment/api --replicas=10 -n vriddhi
   ```

---

### Issue: Memory Leak

**Symptoms:**
- Memory usage grows over time
- Pods eventually OOMKilled
- No corresponding traffic increase

**Diagnosis:**

```bash
# Track memory over time
watch -n 10 "kubectl top pods -n vriddhi"

# Get memory profile
kubectl exec -it deploy/api -n vriddhi -- python -c "
import tracemalloc
tracemalloc.start()
# ... run some operations
snapshot = tracemalloc.take_snapshot()
for stat in snapshot.statistics('lineno')[:10]:
    print(stat)
"
```

**Solutions:**

1. **Restart pods periodically**
   ```yaml
   # Add to deployment
   spec:
     template:
       metadata:
         annotations:
           kubernetes.io/change-cause: "memory-leak-mitigation"
   ```

2. **Profile and fix leaks**
   - Check for unclosed database connections
   - Check for growing caches
   - Check for circular references

---

## Log Analysis

### Finding Errors

```bash
# API errors
kubectl logs -l app.kubernetes.io/component=api -n vriddhi \
  --since=1h | grep -i "error\|exception\|traceback" | head -50

# Group errors by type
kubectl logs -l app.kubernetes.io/component=api -n vriddhi \
  --since=1h | grep -oE '"error":"[^"]*"' | sort | uniq -c | sort -rn

# Find specific request
kubectl logs -l app.kubernetes.io/component=api -n vriddhi \
  --since=1h | grep "correlation_id=abc123"
```

### Grafana Queries (Loki)

```logql
# Error rate over time
sum(rate({namespace="vriddhi", level="error"}[5m])) by (service)

# Slow requests
{namespace="vriddhi"} |= "duration" | json | duration > 1000

# Authentication failures
{namespace="vriddhi", service="api"} |= "authentication failed"
```

---

## Escalation Procedures

### When to Escalate

| Severity | Criteria | Response |
|----------|----------|----------|
| P1 Critical | Complete outage, data loss | Page on-call immediately |
| P2 High | Significant degradation | Contact on-call within 15min |
| P3 Medium | Limited impact | Create ticket, fix within 24h |
| P4 Low | Minor issue | Create ticket, fix within week |

### Escalation Contacts

| Role | Contact | When |
|------|---------|------|
| On-Call Engineer | PagerDuty | P1/P2 issues |
| Tech Lead | Slack @tech-lead | P1 issues, decisions needed |
| Database Admin | Slack @dba | Database issues |
| Infrastructure | Slack @infra | Kubernetes/cloud issues |

### Information to Gather

Before escalating, collect:

1. **Timeline**: When did the issue start?
2. **Impact**: How many users affected?
3. **Changes**: Any recent deployments?
4. **Errors**: Sample error messages
5. **Metrics**: Screenshots from Grafana
6. **Actions**: What have you tried?

---

*Last Updated: 2024-01-20*
