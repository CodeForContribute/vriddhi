# Mobile Security Audit Checklist
## Tensor Portfolio - iOS & Android

This checklist covers security requirements for the Tensor Portfolio mobile applications.
Complete all items before production release.

---

## 1. Authentication & Authorization

### 1.1 Token Management
- [ ] JWT tokens stored in secure storage (Keychain/EncryptedSharedPreferences)
- [ ] Tokens have appropriate expiration times
- [ ] Refresh token rotation implemented
- [ ] Tokens cleared on logout
- [ ] No tokens logged or exposed in debug builds

### 1.2 Biometric Authentication
- [ ] Face ID / Touch ID properly integrated
- [ ] Fallback to PIN when biometrics unavailable
- [ ] Biometric prompt cannot be bypassed
- [ ] Device compromise detection (jailbreak/root)

### 1.3 PIN Security
- [ ] PIN stored as salted hash (SHA-256 minimum)
- [ ] Rate limiting on PIN attempts (5 attempts = 30s lockout)
- [ ] 10 failed attempts force re-authentication
- [ ] PIN change requires current PIN verification

### 1.4 Two-Factor Authentication (2FA)
- [ ] TOTP implementation follows RFC 6238
- [ ] 2FA required for sensitive operations (trades, security settings)
- [ ] Recovery codes properly generated and stored
- [ ] 2FA secrets never logged or transmitted in plaintext

---

## 2. Data Protection

### 2.1 Secure Storage
- [ ] **iOS**: Keychain with `kSecAttrAccessibleAfterFirstUnlock`
- [ ] **Android**: EncryptedSharedPreferences with AES256-GCM
- [ ] Sensitive data encrypted at rest
- [ ] No sensitive data in UserDefaults/SharedPreferences
- [ ] Database encryption enabled (SQLCipher/encrypted Room)

### 2.2 Data in Transit
- [ ] TLS 1.2+ enforced for all connections
- [ ] Certificate pinning implemented
- [ ] No sensitive data in URL parameters
- [ ] Request/response logging disabled in production

### 2.3 Data Minimization
- [ ] Only necessary data stored locally
- [ ] Cached data has appropriate TTL
- [ ] Sensitive data cleared on app termination
- [ ] No PII in analytics/crash reports

---

## 3. Network Security

### 3.1 Certificate Pinning
- [ ] API server certificate pinned
- [ ] Backup pins configured for rotation
- [ ] Pinning failure handled gracefully
- [ ] No connections allowed on pinning failure

### 3.2 API Security
- [ ] All API calls use HTTPS
- [ ] Auth tokens included in headers (not URL)
- [ ] Request signing implemented for sensitive operations
- [ ] API rate limiting awareness

### 3.3 Deep Links
- [ ] Deep link validation implemented
- [ ] No sensitive data in deep link parameters
- [ ] App links / Universal links properly configured
- [ ] Callback URLs validated against whitelist

---

## 4. Code Security

### 4.1 Obfuscation
- [ ] **iOS**: Enable compiler optimizations
- [ ] **Android**: ProGuard/R8 enabled with strong rules
- [ ] Sensitive string encryption
- [ ] Native code for critical operations

### 4.2 Debug Protection
- [ ] Debug builds clearly marked
- [ ] Debugger detection in release builds
- [ ] No debug logs in production
- [ ] BuildConfig.DEBUG checks implemented

### 4.3 Integrity Checks
- [ ] App signature verification
- [ ] Root/jailbreak detection
- [ ] Tampering detection
- [ ] Emulator detection (optional)

---

## 5. Platform-Specific Security

### 5.1 iOS
- [ ] App Transport Security (ATS) enforced
- [ ] Keychain access groups properly configured
- [ ] No UIWebView usage (only WKWebView)
- [ ] Pasteboard security (sensitive data expiration)
- [ ] Data Protection enabled (NSFileProtectionComplete)

### 5.2 Android
- [ ] android:allowBackup="false"
- [ ] android:usesCleartextTraffic="false"
- [ ] Network security config properly set
- [ ] WebView JavaScript disabled by default
- [ ] No exported components unless necessary

---

## 6. Third-Party Dependencies

### 6.1 Dependency Audit
- [ ] All dependencies from trusted sources
- [ ] No known vulnerabilities (npm audit / dependabot)
- [ ] SDK versions up to date
- [ ] Minimal permissions for third-party SDKs

### 6.2 Analytics & Crash Reporting
- [ ] Firebase Crashlytics configured securely
- [ ] No PII in crash reports
- [ ] User opt-out available
- [ ] Data residency compliance

---

## 7. Sensitive Operations

### 7.1 Trade Execution
- [ ] 2FA required for all trades
- [ ] Trade preview shown before execution
- [ ] Confirmation dialog for large trades
- [ ] Rate limiting on trade requests

### 7.2 Broker Connection
- [ ] OAuth state parameter validated
- [ ] Broker tokens encrypted at rest
- [ ] Secure broker callback handling
- [ ] Token refresh handled securely

### 7.3 KYC Data
- [ ] PAN number masked in UI
- [ ] PAN verified but not stored in full
- [ ] Phone/email OTPs expire quickly (5 minutes)
- [ ] OTP attempts rate limited

---

## 8. UI/UX Security

### 8.1 Screen Protection
- [ ] Sensitive screens hidden in app switcher
- [ ] Screenshot prevention on sensitive screens
- [ ] Screen recording detection (optional)
- [ ] Auto-lock after inactivity

### 8.2 Input Validation
- [ ] All user inputs sanitized
- [ ] No XSS in WebViews
- [ ] SQL injection prevention
- [ ] Path traversal prevention

### 8.3 Information Disclosure
- [ ] Error messages don't reveal sensitive info
- [ ] Stack traces not shown to users
- [ ] No sensitive data in notifications
- [ ] Clipboard cleared after sensitive copy

---

## 9. Privacy Compliance

### 9.1 Data Collection
- [ ] Privacy policy link in app
- [ ] Data collection disclosure
- [ ] User consent for analytics
- [ ] GDPR compliance (EU users)

### 9.2 User Rights
- [ ] Account deletion available
- [ ] Data export functionality
- [ ] Consent withdrawal option
- [ ] Clear data retention policy

---

## 10. Testing & Validation

### 10.1 Security Testing
- [ ] Penetration testing completed
- [ ] OWASP MASVS compliance verified
- [ ] Automated security scanning (MobSF)
- [ ] Code review for security issues

### 10.2 Pre-Release Checks
- [ ] No hardcoded secrets
- [ ] No test credentials in code
- [ ] Debug code removed
- [ ] Log statements reviewed

---

## Sign-off

| Role | Name | Date | Signature |
|------|------|------|-----------|
| Security Lead | | | |
| iOS Lead | | | |
| Android Lead | | | |
| Product Owner | | | |

---

## Audit History

| Version | Date | Auditor | Status |
|---------|------|---------|--------|
| 1.0 | | | Pending |

---

## References

- [OWASP MASVS](https://mas.owasp.org/MASVS/)
- [OWASP MASTG](https://mas.owasp.org/MASTG/)
- [Apple Platform Security Guide](https://support.apple.com/guide/security/welcome/web)
- [Android Security Best Practices](https://developer.android.com/topic/security/best-practices)
