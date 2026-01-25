# Tensor Portfolio - Pending Tasks Checklist

**Last Updated:** 2026-01-25

---

## Priority 2: High-Priority (Partial)

### Groww Adapter (No Official API)
- [ ] `authenticate()` - Requires official API or workaround
- [ ] `refresh_token()` - Requires official API
- [ ] `modify_order()` - Requires official API
- [ ] `cancel_order()` - Requires official API

---

## Priority 4: Mobile App Completion

### iOS (`ios/`)
- [ ] Implement certificate pinning with production hashes (`APIClient.swift`)
- [ ] Complete forgot password flow (`AuthFlowView.swift`)
- [ ] Implement biometric authentication
- [ ] Complete portfolio widget (`PortfolioWidget`)
- [ ] Add offline mode support

### Android (`android/`)
- [x] Review and complete any stub implementations
- [x] Add biometric authentication
- [x] Implement home screen widget
- [x] Add offline mode with sync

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

### Unit Tests
- [ ] Sync service tests
- [ ] Import service tests
- [ ] Optimization worker tests
- [ ] Mobile API endpoint tests

### Integration Tests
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
- [ ] API documentation (needs examples)
- [ ] Deployment runbook
- [ ] Troubleshooting guide
- [ ] Developer onboarding guide
- [ ] Architecture decision records (ADRs)

---

## Completed Items

### 2026-01-25 - Android Mobile Features
- [x] Review and complete stub implementations
- [x] Add biometric authentication (BiometricPrompt in LoginScreen and TradeScreen)
- [x] Implement home screen widget (Glance-based PortfolioWidget with WorkManager updates)
- [x] Add offline mode with sync (NetworkMonitor, OfflineCacheManager, SyncWorker)
- [x] Add PriceDao and CachedPrice entity for offline price caching
- [x] Add refresh methods to SyncManager (refreshPortfolios, refreshAllHoldings, refreshPrices)

### 2026-01-25 - Android-Backend Integration
- [x] Create ApiError sealed class hierarchy
- [x] Create RetryInterceptor and RateLimitInterceptor
- [x] Update Modules.kt with new interceptors
- [x] Fix CertificatePinningInterceptor placeholder pins
- [x] Add Reports endpoints to ApiService
- [x] Create SubscriptionPersistence and update WebSocketManager
- [x] Add trade queueing to SyncManager
- [x] Add integration tests for Android and mobile endpoints

---

*Mark items with [x] when completed and move to "Completed Items" section with date.*
