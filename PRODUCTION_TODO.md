# Production Readiness TODO

## Status Legend
- [ ] Not started
- [x] Completed
- [~] In progress

---

## CRITICAL - Must Fix Before Production

### 1. Secrets Management
- [ ] Add `.env` to `.gitignore`
- [ ] Remove `.env` from git history (or rotate all credentials)
- [ ] Generate secure JWT_SECRET_KEY
- [ ] Generate secure SECURITY_ENCRYPTION_KEY
- [ ] Rotate Groww API credentials
- [ ] Document secrets management procedure

### 2. Authentication Security
- [ ] Remove dev mode JWT bypass in `src/tensor_portfolio/api/routes/auth.py:177-199`
- [ ] Remove dev mode password validation bypass in `auth.py:231-234`
- [ ] Implement token blacklisting for logout
- [ ] Add token rotation on refresh

### 3. Remove Hardcoded Fallbacks
- [ ] Remove localhost fallback in `frontend/src/lib/api.ts:3`
- [ ] Remove localhost fallback in `auth.py:254`
- [ ] Fail fast if required env vars missing

---

## HIGH - Security Issues

### 4. Remove Mock Data from Production
- [ ] Remove mock sessions fallback in `frontend/src/app/settings/page.tsx:329-356`
- [ ] Remove mock export fallback in `frontend/src/app/settings/page.tsx:399-421`
- [ ] Remove mock Schedule CG in `frontend/src/app/tax/page.tsx`
- [ ] Remove mock notifications in `frontend/src/components/ui/header.tsx`
- [ ] Replace with proper error states and loading skeletons

### 5. CSP Hardening
- [ ] Remove `unsafe-inline` from CSP where possible
- [ ] Remove `unsafe-eval` from CSP
- [ ] Audit Recharts for CSP compatibility
- [ ] Add CSP nonces for necessary inline scripts

### 6. HTTPS Enforcement
- [ ] Add middleware-level HTTPS enforcement
- [ ] Verify HSTS header working
- [ ] Test in staging environment

### 7. Audit Logging
- [ ] Verify audit logging for all financial operations
- [ ] Log user authentication events
- [ ] Implement immutable audit logs
- [ ] Set retention policy (7 years for financial)

### 8. Encryption at Rest
- [ ] Enable PostgreSQL encryption at rest
- [ ] Encrypt Redis data
- [ ] Document key management

---

## MEDIUM - Configuration

### 9. Environment Variables
- [ ] Complete `.env.example` with all required vars
- [ ] Add `REDIS_PASSWORD` to example
- [ ] Add `JWT_REFRESH_SECRET_KEY` to example
- [ ] Add `FRONTEND_SENTRY_DSN` to example
- [ ] Add startup validation for required vars

### 10. CORS Configuration
- [ ] Validate CORS origins strictly in `config.py:170-178`
- [ ] Remove any wildcard patterns
- [ ] Log suspicious CORS requests

### 11. Rate Limiting
- [ ] Verify rate limiting for optimization endpoint
- [ ] Add rate limiting by user ID (not just IP)
- [ ] Log rate limit violations

### 12. Incomplete Features
- [ ] Document Groww adapter limitations (authenticate, refresh_token, modify_order, cancel_order)
- [ ] Implement or disable corporate actions sync (`sync_service.py:557`)
- [ ] Add feature flags for unsupported operations

---

## MEDIUM - Infrastructure

### 13. Database
- [ ] Verify daily backups working
- [ ] Test restore procedures
- [ ] Document RTO/RPO targets
- [ ] Verify all migrations are production-safe

### 14. Secrets Rotation
- [ ] Document rotation procedure for JWT secrets
- [ ] Document rotation for database passwords
- [ ] Document rotation for API keys
- [ ] Set up alerts for credential expiration

### 15. Redis
- [ ] Verify persistence (`appendonly`) working
- [ ] Add Redis backup strategy
- [ ] Document failover procedures

### 16. Kubernetes
- [ ] Create production overlay with resource limits
- [ ] Configure HPA for auto-scaling
- [ ] Add proper ingress with SSL termination

### 17. CI/CD Pipeline
- [ ] Add SAST (Semgrep or similar)
- [ ] Add secret scanning (git-secrets or TruffleHog)
- [ ] Remove `|| true` from security checks
- [ ] Run migrations BEFORE deployment in CD
- [ ] Add smoke tests before marking deployment successful

---

## MEDIUM - Testing

### 18. Test Coverage
- [ ] Add E2E tests for login flow
- [ ] Add E2E tests for portfolio operations
- [ ] Add security tests (CSRF, XSS, injection)
- [ ] Add load tests for concurrent users
- [ ] Achieve 80% backend coverage

---

## LOW - Documentation

### 19. Deployment Documentation
- [ ] Complete deployment runbook
- [ ] Document backup/restore procedures
- [ ] Document SSL certificate management
- [ ] Create disaster recovery procedures
- [ ] Create incident response playbook

### 20. API Documentation
- [ ] Generate static API documentation
- [ ] Document rate limits per endpoint
- [ ] Document error codes and responses

---

## Progress Tracking

| Priority | Total | Completed | Remaining |
|----------|-------|-----------|-----------|
| Critical | 13    | 0         | 13        |
| High     | 17    | 0         | 17        |
| Medium   | 25    | 0         | 25        |
| Low      | 8     | 0         | 8         |
| **Total**| **63**| **0**     | **63**    |

---

## Notes

- Skip mobile app tasks (Android/iOS)
- Estimated 75-80% production ready
- Focus on security items first
