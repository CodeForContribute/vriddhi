# Tensor Portfolio - Data Retention Policy

## Overview

This document outlines the data retention policies for Tensor Portfolio, ensuring compliance with regulatory requirements (including Indian tax laws and GDPR) while maintaining operational efficiency.

## Purpose

- Ensure compliance with legal and regulatory requirements
- Protect user privacy
- Optimize storage costs
- Maintain system performance
- Support audit and compliance requirements

---

## Retention Schedule

### Financial Data

| Data Type | Retention Period | Legal Basis | Archive Location |
|-----------|-----------------|-------------|------------------|
| Trade Records | 7 years | Income Tax Act (India) | S3 Glacier |
| Tax Lot Records | 7 years | Income Tax Act (India) | S3 Glacier |
| Portfolio History | 7 years | Income Tax Act (India) | S3 Glacier |
| Transaction Receipts | 7 years | Income Tax Act (India) | S3 Glacier |

### Market Data

| Data Type | Retention Period | Purpose | Archive Location |
|-----------|-----------------|---------|------------------|
| Daily Prices | 5 years | Historical analysis | TimescaleDB (compressed) |
| Intraday Prices | 1 year | Short-term analysis | Deleted after archival |
| FII/DII Flows | 3 years | Market analysis | TimescaleDB (compressed) |
| Factor Returns | 5 years | Risk modeling | TimescaleDB (compressed) |

### User Data

| Data Type | Retention Period | Legal Basis | Notes |
|-----------|-----------------|-------------|-------|
| User Profile | Account lifetime + 30 days | Contractual | Anonymized on deletion |
| Authentication Logs | 2 years | Security | Includes login attempts |
| Session Data | 30 days | Operational | Cleared on logout |
| Preferences | Account lifetime | Contractual | |

### System Data

| Data Type | Retention Period | Purpose | Notes |
|-----------|-----------------|---------|-------|
| Audit Logs | 2 years | Compliance | All sensitive operations |
| Error Logs | 90 days | Debugging | Aggregated metrics retained |
| Performance Metrics | 1 year | Optimization | Aggregated to daily |
| Optimization Runs | 1 year | Analysis | Results only |

---

## Data Classification

### Tier 1: Critical (Longest Retention)

- Trade records
- Tax calculations
- Settlement records
- Financial statements

**Requirements:**
- 7-year retention
- Encrypted at rest
- Encrypted in transit
- Immutable audit trail
- Multiple backup copies

### Tier 2: Important (Medium Retention)

- Portfolio positions
- Price history
- Risk calculations
- Factor exposures

**Requirements:**
- 3-5 year retention
- Compressed storage
- Regular backups
- Audit logging

### Tier 3: Operational (Short Retention)

- Session data
- Cache data
- Temporary calculations
- Debug logs

**Requirements:**
- 30-90 day retention
- Regular cleanup
- No PII in logs

---

## Archival Process

### Automated Archival

The archival process runs automatically:

1. **Daily**: Compress and archive old audit logs
2. **Weekly**: Archive optimization run details
3. **Monthly**: Archive old price data chunks
4. **Quarterly**: Full retention compliance audit

### Manual Archival

For ad-hoc archival needs:

```bash
# Archive specific table
python scripts/archive_old_data.py --action archive --table audit_logs

# Generate retention report
python scripts/archive_old_data.py --action report
```

### Archive Format

- **Format**: Compressed JSON (gzip)
- **Naming**: `{table}_{timestamp}_batch{n}.json.gz`
- **Location**: Local disk → S3 Standard-IA → S3 Glacier

### Archive Verification

Before deletion, archives must be verified:

1. Checksum validation
2. Sample data extraction test
3. Row count reconciliation
4. Cross-reference with deletion count

---

## Deletion Procedures

### Standard Deletion

After the retention period expires and data is archived:

```bash
# Verify archives exist
ls -la /var/archive/tensor-portfolio/{table}/

# Delete from database
python scripts/archive_old_data.py --action delete --table {table}
```

### Emergency Deletion

For immediate deletion (security incidents, legal requirements):

1. Document deletion request with authorization
2. Create final backup
3. Execute deletion with audit trail
4. Verify deletion complete
5. Update compliance records

---

## GDPR Compliance

### Right to Access (Article 15)

Users can request their data:

```bash
python scripts/archive_old_data.py --action gdpr-export --user-id {user_id}
```

**Response Time**: Within 30 days

**Includes:**
- Profile information
- Portfolio data
- Trade history
- Holdings
- Tax calculations

### Right to Erasure (Article 17)

Users can request deletion:

```bash
# Anonymization (default - preserves financial records)
python scripts/archive_old_data.py --action gdpr-delete --user-id {user_id}

# Full deletion (when legally permitted)
python scripts/archive_old_data.py --action gdpr-delete --user-id {user_id} --hard-delete
```

**Process:**
1. Receive deletion request
2. Verify user identity
3. Check for legal retention requirements
4. Execute anonymization/deletion
5. Confirm to user within 30 days

### Data That Cannot Be Deleted

Due to regulatory requirements, certain data must be retained:

- Trade records (7 years - Income Tax Act)
- Tax calculations (7 years - Income Tax Act)
- Audit logs related to financial transactions

In such cases, data is:
- Anonymized (personal identifiers removed)
- Retained for legal period only
- Deleted automatically after retention expires

---

## Compliance Monitoring

### Automated Checks

- **Daily**: Verify backup completion
- **Weekly**: Check archive integrity
- **Monthly**: Retention policy audit
- **Quarterly**: Full compliance review

### Reporting

```bash
# Generate compliance report
python scripts/archive_old_data.py --action report
```

**Report Includes:**
- Records per table by age
- Records past retention period
- Archive inventory
- Deletion log
- GDPR request summary

### Audit Trail

All data lifecycle actions are logged:

```json
{
  "timestamp": "2024-01-15T10:30:00Z",
  "action": "archive",
  "table": "audit_logs",
  "records_affected": 50000,
  "archive_location": "s3://bucket/audit_logs/2024/01/",
  "performed_by": "system",
  "authorization": "automated_policy"
}
```

---

## Roles and Responsibilities

### Data Protection Officer (DPO)

- Approve retention policies
- Handle GDPR requests
- Review compliance reports
- Authorize exceptions

### Database Administrators

- Execute archival procedures
- Verify backup integrity
- Manage storage allocation
- Monitor retention compliance

### Development Team

- Implement retention logic
- Maintain archival scripts
- Update policies in code
- Handle technical exceptions

### Security Team

- Monitor data access
- Investigate breaches
- Approve deletion requests
- Audit access controls

---

## Policy Updates

This policy is reviewed:

- **Annually**: Comprehensive review
- **As Needed**: Regulatory changes
- **After Incidents**: Security or compliance events

### Change History

| Version | Date | Changes | Approved By |
|---------|------|---------|-------------|
| 1.0 | 2024-01-15 | Initial policy | DPO |

---

## Contact

For questions about this policy:

- **Data Protection Officer**: dpo@tensor-portfolio.com
- **Compliance Team**: compliance@tensor-portfolio.com
- **GDPR Requests**: privacy@tensor-portfolio.com
