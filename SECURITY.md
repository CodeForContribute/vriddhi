# Security Policy

## Supported Versions

We release patches for security vulnerabilities for the following versions:

| Version | Supported          |
| ------- | ------------------ |
| 1.x.x   | :white_check_mark: |
| < 1.0   | :x:                |

## Reporting a Vulnerability

We take the security of Tensor Portfolio seriously. If you believe you have found a security vulnerability, please report it to us as described below.

### How to Report

**Please do not report security vulnerabilities through public GitHub issues.**

Instead, please report them via email to:

**security@tensor-portfolio.com**

You should receive a response within 48 hours. If for some reason you do not, please follow up via email to ensure we received your original message.

Please include the following information in your report:

- Type of issue (e.g., buffer overflow, SQL injection, cross-site scripting, etc.)
- Full paths of source file(s) related to the issue
- The location of the affected source code (tag/branch/commit or direct URL)
- Any special configuration required to reproduce the issue
- Step-by-step instructions to reproduce the issue
- Proof-of-concept or exploit code (if possible)
- Impact of the issue, including how an attacker might exploit it

### What to Expect

- **Acknowledgment**: We will acknowledge receipt of your vulnerability report within 48 hours.
- **Communication**: We will keep you informed of the progress towards a fix and full announcement.
- **Credit**: We will credit you in the security advisory if you wish (unless you prefer to remain anonymous).

### Safe Harbor

We support safe harbor for security researchers who:

- Make a good faith effort to avoid privacy violations, destruction of data, and interruption or degradation of our services
- Only interact with accounts you own or with explicit permission of the account holder
- Do not exploit a security issue you discover for any reason other than testing
- Report any vulnerability you've discovered promptly
- Do not use automated scanners or tools that generate significant traffic

We will not pursue civil action or initiate a complaint to law enforcement for accidental, good faith violations of this policy.

## Security Measures

### Infrastructure Security

- All data encrypted at rest and in transit (TLS 1.3)
- Network segmentation with private subnets for databases
- Regular security patches and updates
- Intrusion detection and prevention systems
- DDoS protection via Cloudflare

### Application Security

- Input validation on all user inputs
- Parameterized queries to prevent SQL injection
- Content Security Policy (CSP) headers
- HTTP Strict Transport Security (HSTS)
- Rate limiting on all API endpoints
- CSRF protection for state-changing operations

### Authentication & Authorization

- JWT-based authentication with short-lived tokens
- Refresh token rotation
- Bcrypt password hashing with appropriate work factor
- Role-based access control (RBAC)
- Session invalidation on password change

### Data Protection

- Sensitive data encrypted with AES-256
- PAN numbers and phone numbers encrypted at rest
- Broker tokens encrypted before storage
- Regular data backups with encryption
- GDPR-compliant data handling

### Monitoring & Logging

- Centralized logging with audit trail
- Real-time alerting for security events
- Regular security scanning (Snyk, Trivy)
- Penetration testing (annual)

## Security Updates

Security updates are released as soon as possible after a vulnerability is confirmed. We follow responsible disclosure practices:

1. Vulnerability is reported and confirmed
2. Fix is developed and tested
3. Security advisory is prepared
4. Fix is released along with advisory
5. Public disclosure after users have had time to update

Subscribe to our security mailing list for updates:
- Email: security-announce@tensor-portfolio.com

## Bug Bounty Program

We do not currently have a formal bug bounty program, but we recognize security researchers who report valid vulnerabilities in our Hall of Fame.

## Contact

For security concerns, contact:
- Email: security@tensor-portfolio.com
- PGP Key: [Available on request]

For general inquiries:
- Email: support@tensor-portfolio.com
