# Tensor Portfolio - Backup and Restore Procedures

## Overview

This document describes the backup, restore, and data retention procedures for the Tensor Portfolio application. Following these procedures ensures data safety, compliance with regulatory requirements, and quick recovery in case of failures.

## Table of Contents

1. [Backup Strategy](#backup-strategy)
2. [Automated Backups](#automated-backups)
3. [Manual Backup Procedures](#manual-backup-procedures)
4. [Restore Procedures](#restore-procedures)
5. [Point-in-Time Recovery](#point-in-time-recovery)
6. [Data Retention](#data-retention)
7. [Disaster Recovery](#disaster-recovery)
8. [Testing and Verification](#testing-and-verification)

---

## Backup Strategy

### Backup Types

| Type | Frequency | Retention | Storage |
|------|-----------|-----------|---------|
| Full Database | Daily | 30 days | Local + S3 |
| Schema Only | Weekly | 90 days | Local + S3 |
| WAL Archive | Continuous | 7 days | Local + S3 |
| TimescaleDB Chunks | Auto-compressed | Per policy | Database |

### Recovery Point Objective (RPO)

- **Full Backup**: 24 hours (worst case)
- **With WAL**: 5 minutes (continuous archiving)
- **Real-time Replication**: Near-zero (if configured)

### Recovery Time Objective (RTO)

- **Small Database (<10GB)**: < 30 minutes
- **Medium Database (10-100GB)**: < 2 hours
- **Large Database (>100GB)**: < 4 hours

---

## Automated Backups

### Setting Up Automated Backups

1. **Configure environment variables:**

```bash
export POSTGRES_HOST=localhost
export POSTGRES_PORT=5432
export POSTGRES_DB=tensor_portfolio
export POSTGRES_USER=tensor
export POSTGRES_PASSWORD=your_secure_password
export BACKUP_DIR=/var/backups/tensor-portfolio
export BACKUP_RETENTION_DAYS=30
export ENABLE_S3_UPLOAD=true
export S3_BUCKET=your-backup-bucket
```

2. **Set up cron job for daily backups:**

```bash
# Add to crontab (crontab -e)
# Daily full backup at 2 AM
0 2 * * * /opt/tensor-portfolio/scripts/backup_database.sh full --upload >> /var/log/tensor-backup.log 2>&1

# Weekly schema backup on Sunday at 3 AM
0 3 * * 0 /opt/tensor-portfolio/scripts/backup_database.sh schema >> /var/log/tensor-backup.log 2>&1
```

3. **Verify backup automation:**

```bash
# Check last backup
ls -la /var/backups/tensor-portfolio/latest_full.dump

# Check backup logs
tail -f /var/backups/tensor-portfolio/backup.log
```

### Monitoring Backup Health

Set up alerts for:
- Backup job failures
- Backup file size anomalies (sudden increase/decrease)
- Backup age > 25 hours

---

## Manual Backup Procedures

### Full Database Backup

```bash
# Basic full backup
./scripts/backup_database.sh full

# Full backup with S3 upload
./scripts/backup_database.sh full --upload

# Full + schema backup
./scripts/backup_database.sh all
```

### Table-Specific Backup

```bash
# Backup specific table
./scripts/backup_database.sh table trades

# Backup with custom output
pg_dump -h localhost -U tensor -d tensor_portfolio \
    -t trades -t tax_lots \
    -Fc -f /backup/trades_taxlots.dump
```

### Pre-Deployment Backup

Before any deployment or migration:

```bash
# Create timestamped backup
./scripts/backup_database.sh full

# Verify backup
./scripts/restore_database.sh /var/backups/tensor-portfolio/latest_full.dump verify

# Document backup location
echo "Pre-deployment backup: $(readlink /var/backups/tensor-portfolio/latest_full.dump)"
```

---

## Restore Procedures

### Full Database Restore

```bash
# Restore to new database (recommended)
./scripts/restore_database.sh /path/to/backup.dump

# Restore to specific database name
./scripts/restore_database.sh /path/to/backup.dump --target-db tensor_restored

# Restore with parallel jobs
./scripts/restore_database.sh /path/to/backup.dump --parallel 8
```

### Switching to Restored Database

```bash
# 1. Stop application
systemctl stop tensor-portfolio

# 2. Rename databases
psql -U postgres -c "ALTER DATABASE tensor_portfolio RENAME TO tensor_portfolio_old"
psql -U postgres -c "ALTER DATABASE tensor_restored RENAME TO tensor_portfolio"

# 3. Verify
psql -U tensor -d tensor_portfolio -c "SELECT count(*) FROM users"

# 4. Start application
systemctl start tensor-portfolio

# 5. If successful, drop old database after verification period
# psql -U postgres -c "DROP DATABASE tensor_portfolio_old"
```

### Table-Specific Restore

```bash
# Restore single table
./scripts/restore_database.sh /path/to/backup.dump table trades

# Restore from SQL dump
psql -U tensor -d tensor_portfolio < trades_backup.sql
```

### Emergency Restore Checklist

- [ ] Identify correct backup file
- [ ] Verify backup integrity
- [ ] Notify stakeholders of expected downtime
- [ ] Stop application
- [ ] Create snapshot of current state (if possible)
- [ ] Perform restore
- [ ] Verify data integrity
- [ ] Run database migrations if needed
- [ ] Test application functionality
- [ ] Start application
- [ ] Monitor for errors
- [ ] Document incident and resolution

---

## Point-in-Time Recovery

### Prerequisites

1. WAL archiving must be enabled in PostgreSQL:

```sql
-- postgresql.conf
wal_level = replica
archive_mode = on
archive_command = '/opt/tensor-portfolio/scripts/backup_database.sh wal %p %f'
```

### Recovery Steps

1. **Stop PostgreSQL:**
```bash
systemctl stop postgresql
```

2. **Clear data directory:**
```bash
rm -rf /var/lib/postgresql/14/main/*
```

3. **Restore base backup:**
```bash
tar -xzf /backup/base_backup.tar.gz -C /var/lib/postgresql/14/main/
```

4. **Configure recovery:**
```bash
# Create recovery.signal
touch /var/lib/postgresql/14/main/recovery.signal

# Add to postgresql.conf
cat >> /var/lib/postgresql/14/main/postgresql.conf << EOF
restore_command = 'cp /var/backups/tensor-portfolio/wal/%f %p'
recovery_target_time = '2024-01-15 14:30:00+05:30'
recovery_target_action = 'promote'
EOF
```

5. **Start PostgreSQL:**
```bash
systemctl start postgresql
```

6. **Verify recovery:**
```bash
psql -U tensor -d tensor_portfolio -c "SELECT max(created_at) FROM audit_logs"
```

---

## Data Retention

### Retention Policies

| Data Type | Retention Period | Reason |
|-----------|-----------------|--------|
| Trades | 7 years | Tax compliance |
| Tax Lots | 7 years | Tax compliance |
| Prices | 5 years | Historical analysis |
| Audit Logs | 2 years | Compliance |
| Optimization Runs | 1 year | Operational |
| FII/DII Flows | 3 years | Analysis |

### Running Archival

```bash
# Generate retention report
python scripts/archive_old_data.py --action report

# Archive old data (dry run)
python scripts/archive_old_data.py --action archive --dry-run

# Archive old data
python scripts/archive_old_data.py --action archive

# Archive specific table
python scripts/archive_old_data.py --action archive --table audit_logs
```

### GDPR Compliance

```bash
# Export user data (data portability)
python scripts/archive_old_data.py --action gdpr-export --user-id USER_UUID

# Anonymize user (soft delete)
python scripts/archive_old_data.py --action gdpr-delete --user-id USER_UUID

# Hard delete user (permanent)
python scripts/archive_old_data.py --action gdpr-delete --user-id USER_UUID --hard-delete
```

---

## Disaster Recovery

### Disaster Recovery Plan

1. **Assessment (0-15 minutes)**
   - Identify scope of failure
   - Determine data loss extent
   - Assess infrastructure status

2. **Communication (15-30 minutes)**
   - Notify incident commander
   - Update status page
   - Alert key stakeholders

3. **Recovery (30 minutes - 4 hours)**
   - Provision recovery infrastructure
   - Restore from latest backup
   - Verify data integrity

4. **Validation (1-2 hours)**
   - Run integration tests
   - Verify critical workflows
   - Check data consistency

5. **Resumption**
   - Gradually restore traffic
   - Monitor for issues
   - Post-incident review

### Recovery Scenarios

#### Scenario 1: Single Table Corruption

```bash
# Restore affected table from latest backup
./scripts/restore_database.sh /backup/latest.dump table trades
```

#### Scenario 2: Database Server Failure

```bash
# On standby server or new instance
# 1. Restore from S3
aws s3 cp s3://backup-bucket/tensor-portfolio/backups/latest.dump /tmp/

# 2. Restore database
./scripts/restore_database.sh /tmp/latest.dump --target-db tensor_portfolio

# 3. Update DNS/load balancer to point to new server
```

#### Scenario 3: Complete Data Center Failure

```bash
# 1. Provision infrastructure in DR region
# 2. Restore from cross-region S3 backup
# 3. Update DNS
# 4. Notify users of potential data loss window
```

---

## Testing and Verification

### Monthly Backup Test

```bash
#!/bin/bash
# Run monthly to verify backup/restore procedures

# 1. Create fresh backup
./scripts/backup_database.sh full

# 2. Restore to test database
./scripts/restore_database.sh /var/backups/tensor-portfolio/latest_full.dump \
    --target-db tensor_test_restore

# 3. Verify row counts
psql -U tensor -d tensor_test_restore -c "
SELECT
    'users' as table_name, count(*) as rows FROM users
UNION ALL
SELECT 'portfolios', count(*) FROM portfolios
UNION ALL
SELECT 'trades', count(*) FROM trades
UNION ALL
SELECT 'holdings', count(*) FROM holdings;
"

# 4. Run integrity checks
psql -U tensor -d tensor_test_restore -c "
SELECT
    (SELECT count(*) FROM holdings) as holdings_count,
    (SELECT count(DISTINCT portfolio_id) FROM holdings) as portfolios_with_holdings,
    (SELECT count(*) FROM portfolios) as total_portfolios;
"

# 5. Cleanup
psql -U postgres -c "DROP DATABASE tensor_test_restore"
```

### Quarterly DR Drill

1. Simulate failure scenario
2. Execute DR procedure
3. Measure RTO and RPO
4. Document lessons learned
5. Update procedures as needed

---

## Appendix

### Useful Commands

```bash
# List all backups
ls -la /var/backups/tensor-portfolio/

# Check backup size
du -sh /var/backups/tensor-portfolio/*

# Verify backup integrity
pg_restore -l /path/to/backup.dump | head -20

# Check TimescaleDB compression status
psql -c "SELECT * FROM timescaledb_information.compression_settings"

# Check continuous aggregate status
psql -c "SELECT * FROM timescaledb_information.continuous_aggregates"
```

### Troubleshooting

**Backup fails with "connection refused"**
- Check PostgreSQL is running
- Verify credentials in environment variables
- Check pg_hba.conf allows connections

**Restore fails with "role does not exist"**
- Create required roles before restore
- Use `--no-owner` flag in pg_restore

**S3 upload fails**
- Verify AWS credentials configured
- Check S3 bucket permissions
- Verify network connectivity

### Contact Information

- **On-Call DBA**: dba-oncall@tensor-portfolio.com
- **Infrastructure Team**: infra@tensor-portfolio.com
- **Emergency Hotline**: +91-XXX-XXX-XXXX
