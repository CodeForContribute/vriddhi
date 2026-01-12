# Tensor Portfolio - Security Policy & Guidelines

This document outlines the security policies, practices, and guidelines for the Tensor Portfolio platform.

## Table of Contents

1. [Security Principles](#security-principles)
2. [Authentication & Authorization](#authentication--authorization)
3. [Data Protection](#data-protection)
4. [API Security](#api-security)
5. [Infrastructure Security](#infrastructure-security)
6. [Secure Development](#secure-development)
7. [Incident Response](#incident-response)
8. [Compliance](#compliance)

---

## Security Principles

### Defense in Depth

We implement multiple layers of security controls:

```
┌─────────────────────────────────────────────────────────────┐
│                    Security Layers                          │
├─────────────────────────────────────────────────────────────┤
│  Layer 1: Perimeter (Firewall, WAF, DDoS Protection)       │
│  Layer 2: Network (VPC, Security Groups, Network Policies) │
│  Layer 3: Application (Auth, Input Validation, CORS)       │
│  Layer 4: Data (Encryption at Rest & Transit)              │
│  Layer 5: Monitoring (Logging, Alerting, SIEM)             │
└─────────────────────────────────────────────────────────────┘
```

### Least Privilege

- Users receive minimum permissions needed
- Service accounts have limited scope
- Database connections use role-specific credentials
- API keys are scoped to specific operations

### Zero Trust

- All requests are authenticated, regardless of source
- Internal services use mutual TLS
- No implicit trust based on network location

---

## Authentication & Authorization

### User Authentication

#### Password Requirements

| Requirement | Value |
|-------------|-------|
| Minimum length | 10 characters |
| Complexity | Upper, lower, number, special |
| Max age | 90 days (recommended) |
| History | Last 5 passwords blocked |
| Lockout | 5 failed attempts → 15 min lockout |

#### Password Storage

```python
# Bcrypt with work factor of 12
import bcrypt
hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12))
```

#### JWT Tokens

| Token Type | Lifetime | Storage |
|------------|----------|---------|
| Access Token | 15 minutes | Memory only |
| Refresh Token | 7 days | httpOnly cookie |

**Token Structure:**
```json
{
  "sub": "user_id",
  "email": "user@example.com",
  "roles": ["user"],
  "iat": 1704067200,
  "exp": 1704068100,
  "jti": "unique_token_id"
}
```

#### Token Refresh Flow

```
Client                    API                     Redis
   │                       │                        │
   │──── Access Token ────▶│                        │
   │                       │──── Validate ─────────▶│
   │                       │◀─── Valid ────────────│
   │◀─── Response ─────────│                        │
   │                       │                        │
   │                       │                        │
   │──── Expired Token ───▶│                        │
   │◀─── 401 + New Token ──│                        │
   │                       │                        │
```

### API Key Authentication

For service-to-service communication:

```http
Authorization: Bearer sk_live_xxxxxxxxxxxxxxxxxxxx
X-API-Key: ak_xxxxxxxxxxxxxxxxxxxx
```

**API Key Scopes:**
- `read:portfolio` - Read portfolio data
- `write:portfolio` - Modify portfolio
- `execute:trades` - Execute trades
- `read:market` - Market data access

### Role-Based Access Control (RBAC)

| Role | Permissions |
|------|-------------|
| User | Own portfolio, trades, analytics |
| Premium | + Advanced analytics, optimization |
| Admin | + User management, system config |
| Super Admin | + All permissions |

---

## Data Protection

### Encryption at Rest

| Data Type | Encryption | Key Management |
|-----------|------------|----------------|
| Database | AES-256 (TDE) | Cloud KMS |
| Backups | AES-256 | Separate keys |
| Redis | Not encrypted | Internal network only |
| Files | AES-256 | Object storage encryption |

### Encryption in Transit

- TLS 1.3 minimum for all connections
- Perfect Forward Secrecy (PFS) enabled
- HSTS with 1-year max-age
- Certificate pinning for mobile apps

### Sensitive Data Handling

#### Data Classification

| Classification | Examples | Handling |
|----------------|----------|----------|
| Public | API docs, pricing | No restrictions |
| Internal | System logs, metrics | Access controlled |
| Confidential | User data, portfolios | Encrypted, logged |
| Restricted | PAN, broker tokens | Encrypted, audited |

#### PII Encryption

```python
from cryptography.fernet import Fernet

class SensitiveDataEncryptor:
    def __init__(self, key: bytes):
        self.cipher = Fernet(key)

    def encrypt(self, data: str) -> str:
        return self.cipher.encrypt(data.encode()).decode()

    def decrypt(self, encrypted: str) -> str:
        return self.cipher.decrypt(encrypted.encode()).decode()

# Usage
encryptor = SensitiveDataEncryptor(settings.ENCRYPTION_KEY)
encrypted_pan = encryptor.encrypt(pan_number)
```

### Data Retention

| Data Type | Retention | Justification |
|-----------|-----------|---------------|
| User accounts | Account lifetime + 30 days | Service requirement |
| Trades | 7 years | Tax compliance (India) |
| Tax lots | 7 years | Tax compliance |
| Audit logs | 2 years | Compliance, debugging |
| Session logs | 90 days | Security analysis |
| Prices | 5 years | Analytics |

### Data Deletion (GDPR)

Users can request deletion via:
1. Self-service: Settings → Delete Account
2. Email: privacy@tensor-portfolio.com

**Deletion Process:**
1. Verify identity
2. Export user data (optional)
3. Anonymize/delete personal data
4. Retain transaction records (legal requirement)
5. Confirm deletion within 30 days

---

## API Security

### Input Validation

All inputs are validated using Pydantic:

```python
from pydantic import BaseModel, EmailStr, constr, validator

class UserCreate(BaseModel):
    email: EmailStr
    password: constr(min_length=10, max_length=128)
    full_name: constr(min_length=1, max_length=255)

    @validator('password')
    def password_complexity(cls, v):
        if not re.search(r'[A-Z]', v):
            raise ValueError('Password must contain uppercase')
        if not re.search(r'[a-z]', v):
            raise ValueError('Password must contain lowercase')
        if not re.search(r'\d', v):
            raise ValueError('Password must contain digit')
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', v):
            raise ValueError('Password must contain special char')
        return v
```

### SQL Injection Prevention

Always use parameterized queries:

```python
# GOOD - Parameterized
result = await db.execute(
    select(Holdings).where(Holdings.portfolio_id == portfolio_id)
)

# BAD - String concatenation (NEVER DO THIS)
# result = await db.execute(f"SELECT * FROM holdings WHERE portfolio_id = '{portfolio_id}'")
```

### XSS Prevention

- Content Security Policy headers
- Output encoding in templates
- React's automatic escaping

```python
# CSP Header
"Content-Security-Policy": (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.example.com; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: https:; "
    "font-src 'self' https://fonts.gstatic.com; "
    "connect-src 'self' https://api.tensor-portfolio.com; "
    "frame-ancestors 'none'; "
    "form-action 'self';"
)
```

### CSRF Protection

- SameSite=Strict cookies
- CSRF tokens for state-changing operations
- Origin header validation

### Rate Limiting

| Endpoint | Limit | Window |
|----------|-------|--------|
| Login | 5 | 15 minutes |
| API (authenticated) | 1000 | 1 hour |
| API (unauthenticated) | 100 | 1 hour |
| Optimization | 10 | 1 hour |
| Password reset | 3 | 1 hour |

### Security Headers

```python
SECURITY_HEADERS = {
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "X-XSS-Protection": "1; mode=block",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains; preload",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cache-Control": "no-store, no-cache, must-revalidate",
}
```

---

## Infrastructure Security

### Network Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Public Internet                       │
└─────────────────────────────┬───────────────────────────────┘
                              │
                    ┌─────────┴─────────┐
                    │   Load Balancer   │  ← TLS Termination
                    │   (WAF Enabled)   │  ← DDoS Protection
                    └─────────┬─────────┘
                              │
┌─────────────────────────────┼───────────────────────────────┐
│                     Public Subnet                            │
│         ┌───────────────────┴───────────────────┐           │
│         │           Ingress Controller           │           │
│         └───────────────────┬───────────────────┘           │
└─────────────────────────────┼───────────────────────────────┘
                              │
┌─────────────────────────────┼───────────────────────────────┐
│                    Private Subnet                            │
│   ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐       │
│   │   API   │  │ Frontend│  │ Workers │  │  Beat   │       │
│   └────┬────┘  └─────────┘  └────┬────┘  └─────────┘       │
│        │                         │                           │
│        └────────────┬────────────┘                          │
│                     │                                        │
│   ┌─────────────────┴─────────────────┐                     │
│   │          Data Subnet              │                     │
│   │   ┌─────────┐    ┌─────────┐     │                     │
│   │   │PostgreSQL│    │  Redis  │     │                     │
│   │   └─────────┘    └─────────┘     │                     │
│   └───────────────────────────────────┘                     │
└─────────────────────────────────────────────────────────────┘
```

### Kubernetes Security

#### Pod Security Standards

```yaml
apiVersion: v1
kind: Pod
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    fsGroup: 1000
  containers:
  - name: api
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop:
          - ALL
```

#### Network Policies

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-policy
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: ingress
    ports:
    - port: 8000
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: postgres
    - podSelector:
        matchLabels:
          app: redis
```

### Secrets Management

- Kubernetes Secrets (encrypted at rest)
- External secrets from AWS Secrets Manager / HashiCorp Vault
- No secrets in code or environment variables in git

```yaml
# External Secrets Operator
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata:
  name: tensor-portfolio-secrets
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: aws-secrets-manager
    kind: SecretStore
  target:
    name: tensor-portfolio-secrets
  data:
  - secretKey: JWT_SECRET_KEY
    remoteRef:
      key: tensor-portfolio/jwt-secret
```

---

## Secure Development

### Code Review Requirements

All code changes require:
- At least 1 approving review
- All CI checks passing
- Security scan (Snyk) passing
- No high/critical vulnerabilities

### Security Testing

| Test Type | Frequency | Tool |
|-----------|-----------|------|
| SAST | Every PR | Snyk Code |
| Dependency scan | Every PR | Snyk Open Source |
| Container scan | Every build | Trivy |
| DAST | Weekly | OWASP ZAP |
| Penetration test | Annually | External vendor |

### Vulnerability Management

| Severity | SLA |
|----------|-----|
| Critical | 24 hours |
| High | 7 days |
| Medium | 30 days |
| Low | 90 days |

---

## Incident Response

### Severity Levels

| Level | Description | Response Time |
|-------|-------------|---------------|
| P1 | Active breach, data exposure | Immediate |
| P2 | Potential breach, critical vuln | 4 hours |
| P3 | Security weakness | 24 hours |
| P4 | Minor security issue | 7 days |

### Response Process

1. **Detection**: Automated alerting or manual report
2. **Triage**: Assess severity and scope
3. **Containment**: Isolate affected systems
4. **Eradication**: Remove threat
5. **Recovery**: Restore services
6. **Lessons Learned**: Post-incident review

### Communication

| Stakeholder | P1 | P2 | P3 | P4 |
|-------------|----|----|----|----|
| Security team | Immediate | 4h | 24h | Weekly |
| Engineering | Immediate | 4h | 24h | - |
| Management | 1h | 8h | - | - |
| Legal | 4h | 24h | - | - |
| Users | If data breach | If affected | - | - |

---

## Compliance

### Regulatory Requirements

| Regulation | Applicability | Status |
|------------|---------------|--------|
| IT Act 2000 (India) | All operations | Compliant |
| SEBI Guidelines | Investment advice | N/A (not SEBI registered) |
| GDPR | EU users | Compliant |
| PCI DSS | Payment processing | N/A (no payment storage) |

### Security Certifications

- SOC 2 Type II (planned)
- ISO 27001 (planned)

### Audit Trail

All sensitive operations are logged:

```python
@audit_log(action=AuditAction.TRADE_EXECUTED)
async def execute_trade(trade: TradeRequest, user: User):
    # Trade execution logic
    pass
```

Logged fields:
- User ID
- Action
- Entity type/ID
- IP address
- Timestamp
- Request details
- Result (success/failure)

---

## Security Checklist

### Development

- [ ] Input validation on all user inputs
- [ ] Parameterized database queries
- [ ] Sensitive data encrypted
- [ ] Security headers configured
- [ ] Dependencies up to date
- [ ] No secrets in code

### Deployment

- [ ] TLS configured correctly
- [ ] Secrets from secrets manager
- [ ] Network policies applied
- [ ] Resource limits set
- [ ] Security scanning passed

### Operations

- [ ] Logging enabled
- [ ] Alerting configured
- [ ] Backups encrypted
- [ ] Access reviewed regularly
- [ ] Incident response tested

---

*Last Updated: 2024-01-20*
*Document Owner: Security Team*
*Review Frequency: Quarterly*
