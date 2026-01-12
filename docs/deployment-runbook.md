# Tensor Portfolio - Deployment Runbook

This runbook provides step-by-step instructions for deploying Tensor Portfolio to staging and production environments.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Environment Overview](#environment-overview)
3. [Pre-Deployment Checklist](#pre-deployment-checklist)
4. [Deployment Procedures](#deployment-procedures)
5. [Rollback Procedures](#rollback-procedures)
6. [Post-Deployment Verification](#post-deployment-verification)
7. [Emergency Procedures](#emergency-procedures)

---

## Prerequisites

### Tools Required
- Docker 24+ and Docker Compose 2.20+
- kubectl 1.28+ (for Kubernetes deployments)
- Helm 3.12+ (optional)
- Git
- PostgreSQL client (psql)
- Redis CLI
- k6 (for load testing)

### Access Required
- SSH access to deployment servers
- Container registry credentials
- Database credentials (read from secrets manager)
- Kubernetes cluster access (kubeconfig)
- Monitoring dashboards access

### Environment Variables
Ensure these are configured in your deployment environment:

```bash
# Required
DB_USER=tensor_user
DB_PASSWORD=<from-secrets-manager>
DB_NAME=tensor_portfolio
REDIS_PASSWORD=<from-secrets-manager>
JWT_SECRET_KEY=<from-secrets-manager>
JWT_REFRESH_SECRET_KEY=<from-secrets-manager>

# Optional
SENTRY_DSN=<sentry-dsn>
ENVIRONMENT=production
LOG_LEVEL=WARNING
```

---

## Environment Overview

| Environment | Purpose | URL | Deployment |
|-------------|---------|-----|------------|
| Development | Local development | localhost:3000 | Docker Compose |
| Staging | Pre-production testing | staging.tensor-portfolio.com | Kubernetes |
| Production | Live environment | tensor-portfolio.com | Kubernetes |

### Infrastructure Components

```
┌─────────────────────────────────────────────────────────┐
│                    Production Environment                │
├─────────────────────────────────────────────────────────┤
│  Load Balancer (Ingress NGINX)                          │
│       ↓                                                  │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐                 │
│  │ API x5  │  │Worker x4│  │Frontend │                 │
│  │         │  │         │  │   x3    │                 │
│  └────┬────┘  └────┬────┘  └─────────┘                 │
│       │            │                                     │
│  ┌────┴────────────┴────┐                               │
│  │     PostgreSQL       │  ┌─────────┐                  │
│  │    (TimescaleDB)     │  │  Redis  │                  │
│  └──────────────────────┘  └─────────┘                  │
└─────────────────────────────────────────────────────────┘
```

---

## Pre-Deployment Checklist

### Code Quality

- [ ] All tests passing on CI
- [ ] Code review approved
- [ ] Security scan passed (Snyk/Trivy)
- [ ] No critical/high vulnerabilities
- [ ] Linting passed (ruff, eslint)
- [ ] Type checking passed (mypy, tsc)

### Database

- [ ] Database migrations reviewed
- [ ] Migrations tested on staging
- [ ] Backup taken before deployment
- [ ] Rollback migration ready

### Infrastructure

- [ ] Container images built and pushed
- [ ] Image tags verified
- [ ] Kubernetes manifests reviewed
- [ ] Resource limits appropriate
- [ ] Secrets updated if needed

### Monitoring

- [ ] Alerting configured
- [ ] Dashboard accessible
- [ ] On-call engineer notified
- [ ] Rollback procedure documented

### Communication

- [ ] Team notified of deployment window
- [ ] Status page updated (if applicable)
- [ ] Support team informed

---

## Deployment Procedures

### Option A: Docker Compose Deployment

For simple/single-server deployments.

#### Step 1: Prepare the Server

```bash
# SSH to server
ssh deploy@tensor-portfolio-server

# Navigate to project directory
cd /opt/tensor-portfolio

# Pull latest code
git fetch origin
git checkout v1.2.0  # or specific version
```

#### Step 2: Pull New Images

```bash
# Login to container registry
docker login ghcr.io

# Pull images
docker compose -f docker-compose.yml -f docker-compose.prod.yml pull
```

#### Step 3: Run Database Migrations

```bash
# Run migrations
docker compose -f docker-compose.yml -f docker-compose.prod.yml run --rm api \
  alembic upgrade head

# Verify migration
docker compose exec db psql -U tensor_user -d tensor_portfolio -c \
  "SELECT version_num FROM alembic_version;"
```

#### Step 4: Deploy with Zero-Downtime

```bash
# Scale up new version alongside old
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --no-deps --scale api=4

# Wait for health checks
sleep 30

# Verify new containers healthy
docker compose ps

# Remove old containers
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --remove-orphans
```

#### Step 5: Verify Deployment

```bash
# Check health endpoints
curl -s http://localhost/health | jq .
curl -s http://localhost/health/ready | jq .

# Check logs for errors
docker compose logs --tail=100 api | grep -i error

# Run smoke test
./tests/load/run_tests.sh quick local
```

---

### Option B: Kubernetes Deployment

For production Kubernetes clusters.

#### Step 1: Verify Cluster Access

```bash
# Verify kubectl context
kubectl config current-context
# Should show: tensor-portfolio-production

# Verify namespace exists
kubectl get namespace tensor-portfolio
```

#### Step 2: Update Image Tags

```bash
# Edit kustomization.yaml or use kubectl set image
cd k8s/overlays/production

# Update image tags
cat <<EOF > version-patch.yaml
images:
  - name: tensor-portfolio/api
    newName: ghcr.io/tensor-portfolio/api
    newTag: v1.2.0
  - name: tensor-portfolio/frontend
    newName: ghcr.io/tensor-portfolio/frontend
    newTag: v1.2.0
EOF

# Verify changes
kubectl kustomize . | grep "image:"
```

#### Step 3: Run Database Migrations

```bash
# Create migration job
kubectl apply -f - <<EOF
apiVersion: batch/v1
kind: Job
metadata:
  name: db-migrate-v1-2-0
  namespace: tensor-portfolio
spec:
  template:
    spec:
      restartPolicy: Never
      containers:
      - name: migrate
        image: ghcr.io/tensor-portfolio/api:v1.2.0
        command: ["alembic", "upgrade", "head"]
        envFrom:
        - configMapRef:
            name: tensor-portfolio-config
        - secretRef:
            name: tensor-portfolio-secrets
EOF

# Wait for migration to complete
kubectl wait --for=condition=complete job/db-migrate-v1-2-0 -n tensor-portfolio --timeout=300s

# Check migration logs
kubectl logs job/db-migrate-v1-2-0 -n tensor-portfolio
```

#### Step 4: Apply Deployment

```bash
# Apply changes
kubectl apply -k k8s/overlays/production

# Watch rollout
kubectl rollout status deployment/api -n tensor-portfolio --timeout=300s
kubectl rollout status deployment/frontend -n tensor-portfolio --timeout=300s
kubectl rollout status deployment/worker -n tensor-portfolio --timeout=300s
```

#### Step 5: Verify Deployment

```bash
# Check pod status
kubectl get pods -n tensor-portfolio

# Check all pods are ready
kubectl wait --for=condition=ready pod -l app.kubernetes.io/name=tensor-portfolio \
  -n tensor-portfolio --timeout=120s

# Check service endpoints
kubectl get endpoints -n tensor-portfolio

# Test health endpoint through ingress
curl -s https://api.tensor-portfolio.com/health | jq .

# Check recent logs
kubectl logs -l app.kubernetes.io/component=api -n tensor-portfolio --tail=50
```

---

### Database Migration Procedure

#### Standard Migration

```bash
# 1. Create backup before migration
./scripts/backup_database.sh

# 2. Test migration on staging first
kubectl exec -it deploy/api -n tensor-portfolio-staging -- alembic upgrade head

# 3. Verify staging works
curl -s https://staging-api.tensor-portfolio.com/health

# 4. Run on production
kubectl exec -it deploy/api -n tensor-portfolio -- alembic upgrade head
```

#### Data Migration (Large Tables)

For migrations involving large data changes:

```bash
# 1. Schedule during low-traffic window
# 2. Enable maintenance mode (optional)
kubectl patch ingress tensor-portfolio-ingress -n tensor-portfolio \
  -p '{"metadata":{"annotations":{"nginx.ingress.kubernetes.io/custom-http-errors":"503"}}}'

# 3. Run migration
kubectl exec -it deploy/api -n tensor-portfolio -- alembic upgrade head

# 4. Disable maintenance mode
kubectl patch ingress tensor-portfolio-ingress -n tensor-portfolio \
  -p '{"metadata":{"annotations":{"nginx.ingress.kubernetes.io/custom-http-errors":""}}}'
```

---

## Rollback Procedures

### Kubernetes Rollback

#### Immediate Rollback (Same Config)

```bash
# Rollback to previous revision
kubectl rollout undo deployment/api -n tensor-portfolio
kubectl rollout undo deployment/frontend -n tensor-portfolio
kubectl rollout undo deployment/worker -n tensor-portfolio

# Verify rollback
kubectl rollout status deployment/api -n tensor-portfolio
```

#### Rollback to Specific Version

```bash
# Check revision history
kubectl rollout history deployment/api -n tensor-portfolio

# Rollback to specific revision
kubectl rollout undo deployment/api -n tensor-portfolio --to-revision=5
```

### Docker Compose Rollback

```bash
# Stop current deployment
docker compose -f docker-compose.yml -f docker-compose.prod.yml down

# Checkout previous version
git checkout v1.1.0

# Pull old images
docker compose -f docker-compose.yml -f docker-compose.prod.yml pull

# Start old version
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

### Database Rollback

```bash
# Check current version
kubectl exec -it deploy/api -n tensor-portfolio -- alembic current

# Rollback one version
kubectl exec -it deploy/api -n tensor-portfolio -- alembic downgrade -1

# Rollback to specific version
kubectl exec -it deploy/api -n tensor-portfolio -- alembic downgrade 001
```

### Emergency: Restore from Backup

```bash
# Stop application (prevent writes)
kubectl scale deployment/api --replicas=0 -n tensor-portfolio
kubectl scale deployment/worker --replicas=0 -n tensor-portfolio

# Restore database
./scripts/restore_database.sh /backups/tensor_portfolio_20240120_030000.sql.gz

# Restart application
kubectl scale deployment/api --replicas=5 -n tensor-portfolio
kubectl scale deployment/worker --replicas=4 -n tensor-portfolio
```

---

## Post-Deployment Verification

### Health Checks

```bash
# API health
curl -s https://api.tensor-portfolio.com/health | jq .
# Expected: {"status": "healthy", ...}

# Ready check (includes dependencies)
curl -s https://api.tensor-portfolio.com/health/ready | jq .
# Expected: {"status": "ready", "database": "connected", "redis": "connected"}

# Frontend health
curl -s https://tensor-portfolio.com/api/health | jq .
```

### Functional Verification

```bash
# Run smoke tests
./tests/load/run_tests.sh quick production

# Verify key endpoints
curl -s -X POST https://api.tensor-portfolio.com/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "test@example.com", "password": "test123"}'
```

### Monitoring Checks

1. **Grafana Dashboard**
   - Check error rate (should be < 1%)
   - Check latency P95 (should be < 500ms)
   - Check request rate (normal traffic)

2. **Log Analysis**
   ```bash
   # Check for errors in last 10 minutes
   kubectl logs -l app.kubernetes.io/component=api -n tensor-portfolio \
     --since=10m | grep -i error | head -20
   ```

3. **Alertmanager**
   - Verify no new alerts firing
   - Check alert history

### Performance Verification

```bash
# Quick load test
k6 run --vus 10 --duration 1m \
  -e BASE_URL=https://api.tensor-portfolio.com \
  tests/load/load_test.js

# Compare metrics with pre-deployment baseline
```

---

## Emergency Procedures

### High Error Rate

```bash
# 1. Check current error rate
kubectl logs -l app.kubernetes.io/component=api -n tensor-portfolio --tail=100 | grep -c ERROR

# 2. If > 5% errors, rollback immediately
kubectl rollout undo deployment/api -n tensor-portfolio

# 3. Page on-call engineer
# 4. Create incident ticket
```

### Database Connection Issues

```bash
# 1. Check database connectivity
kubectl exec -it deploy/api -n tensor-portfolio -- python -c \
  "from tensor_portfolio.config import settings; print('DB OK')"

# 2. Check connection pool
kubectl exec -it deploy/api -n tensor-portfolio -- python -c \
  "import asyncio; from tensor_portfolio.database import get_pool_status; print(asyncio.run(get_pool_status()))"

# 3. Restart affected pods
kubectl rollout restart deployment/api -n tensor-portfolio
```

### Memory/CPU Issues

```bash
# 1. Check resource usage
kubectl top pods -n tensor-portfolio

# 2. If pods OOMKilled, increase limits
kubectl patch deployment api -n tensor-portfolio -p \
  '{"spec":{"template":{"spec":{"containers":[{"name":"api","resources":{"limits":{"memory":"4Gi"}}}]}}}}'

# 3. Or scale horizontally
kubectl scale deployment/api --replicas=8 -n tensor-portfolio
```

### Complete Outage

```bash
# 1. Check all pods
kubectl get pods -n tensor-portfolio

# 2. Check events
kubectl get events -n tensor-portfolio --sort-by='.lastTimestamp'

# 3. Check node status
kubectl get nodes

# 4. If cluster issue, contact infrastructure team
# 5. If application issue, rollback to last known good version

# 6. Enable maintenance page
kubectl apply -f k8s/maintenance-page.yaml
```

---

## Deployment Schedule

### Regular Deployments

- **Staging**: Automated on merge to `main` branch
- **Production**: Manual approval, during business hours (IST 10:00-18:00)

### Maintenance Windows

- **Preferred**: Tuesday/Wednesday, 02:00-06:00 IST
- **Avoid**: Market hours (09:00-15:30 IST), Month-end

### Notification Template

```
Subject: [Tensor Portfolio] Production Deployment - v1.2.0

Team,

We will be deploying version 1.2.0 to production today.

Deployment Window: 2024-01-20 14:00-15:00 IST
Expected Downtime: None (rolling deployment)

Changes:
- Feature X
- Bug fix Y
- Performance improvement Z

Rollback Plan: Kubernetes rollback to v1.1.0

On-call: @engineer-name
Dashboard: https://grafana.tensor-portfolio.com

Please reach out if you have concerns.
```

---

## Appendix: Useful Commands

### Kubernetes Quick Reference

```bash
# Get all resources
kubectl get all -n tensor-portfolio

# Describe pod issues
kubectl describe pod <pod-name> -n tensor-portfolio

# Get pod logs
kubectl logs <pod-name> -n tensor-portfolio -f

# Execute into pod
kubectl exec -it <pod-name> -n tensor-portfolio -- /bin/sh

# Port forward for debugging
kubectl port-forward svc/api-service 8000:8000 -n tensor-portfolio

# Scale deployment
kubectl scale deployment/api --replicas=5 -n tensor-portfolio
```

### Docker Compose Quick Reference

```bash
# View logs
docker compose logs -f api

# Restart service
docker compose restart api

# Execute command
docker compose exec api python -c "print('test')"

# View resource usage
docker stats
```

---

*Last Updated: 2024-01-20*
