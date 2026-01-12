#!/usr/bin/env python3
"""
Tensor Portfolio - Data Retention and Archival Script

Manages data lifecycle including:
- Archiving old data to cold storage
- Applying retention policies
- GDPR-compliant user data deletion
- Audit log management
- Generating compliance reports

Usage:
    python archive_old_data.py --action [archive|delete|gdpr-delete|report]
"""

import argparse
import csv
import gzip
import json
import logging
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import UUID

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

try:
    import boto3
    HAS_BOTO3 = True
except ImportError:
    HAS_BOTO3 = False

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# =============================================================================
# Configuration
# =============================================================================

# Database connection
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://tensor:tensor@localhost:5432/tensor_portfolio"
)

# Archive settings
ARCHIVE_DIR = Path(os.getenv("ARCHIVE_DIR", "/var/archive/tensor-portfolio"))
S3_BUCKET = os.getenv("S3_ARCHIVE_BUCKET", "")
S3_PREFIX = os.getenv("S3_ARCHIVE_PREFIX", "tensor-portfolio/archive")

# Retention periods (in days)
RETENTION_POLICIES = {
    "audit_logs": 365 * 2,        # 2 years
    "optimization_runs": 365,     # 1 year
    "trades": 365 * 7,            # 7 years (tax compliance)
    "tax_lots": 365 * 7,          # 7 years (tax compliance)
    "prices": 365 * 5,            # 5 years
    "factor_returns": 365 * 5,    # 5 years
    "fii_dii_flows": 365 * 3,     # 3 years
    "market_regime_states": 365 * 3,  # 3 years
}

# GDPR compliance
GDPR_RETENTION_DAYS = 30  # Data retention after deletion request

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(ARCHIVE_DIR / "archive.log") if ARCHIVE_DIR.exists() else logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


# =============================================================================
# Database Connection
# =============================================================================

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
Session = sessionmaker(bind=engine)


def get_session():
    """Get database session."""
    return Session()


# =============================================================================
# Archive Functions
# =============================================================================

def archive_table_data(
    table_name: str,
    date_column: str,
    cutoff_date: datetime,
    batch_size: int = 10000
) -> Dict[str, Any]:
    """
    Archive old data from a table to compressed files.

    Args:
        table_name: Name of the table to archive
        date_column: Name of the date column to filter by
        cutoff_date: Archive records older than this date
        batch_size: Number of records per batch

    Returns:
        Summary of archived data
    """
    logger.info(f"Archiving {table_name} data older than {cutoff_date}")

    session = get_session()
    archive_path = ARCHIVE_DIR / table_name / cutoff_date.strftime("%Y/%m")
    archive_path.mkdir(parents=True, exist_ok=True)

    total_archived = 0
    archive_files = []

    try:
        # Count records to archive
        count_query = text(f"""
            SELECT COUNT(*) FROM {table_name}
            WHERE {date_column} < :cutoff_date
        """)
        total_count = session.execute(count_query, {"cutoff_date": cutoff_date}).scalar()

        logger.info(f"Found {total_count} records to archive in {table_name}")

        if total_count == 0:
            return {"table": table_name, "archived": 0, "files": []}

        # Get column names
        columns_query = text("""
            SELECT column_name FROM information_schema.columns
            WHERE table_name = :table_name AND table_schema = 'public'
            ORDER BY ordinal_position
        """)
        columns = [row[0] for row in session.execute(columns_query, {"table_name": table_name})]

        # Archive in batches
        offset = 0
        batch_num = 0

        while offset < total_count:
            batch_query = text(f"""
                SELECT * FROM {table_name}
                WHERE {date_column} < :cutoff_date
                ORDER BY {date_column}
                LIMIT :limit OFFSET :offset
            """)

            rows = session.execute(
                batch_query,
                {"cutoff_date": cutoff_date, "limit": batch_size, "offset": offset}
            ).fetchall()

            if not rows:
                break

            # Write to compressed JSON file
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            archive_file = archive_path / f"{table_name}_{timestamp}_batch{batch_num}.json.gz"

            data = [dict(zip(columns, [serialize_value(v) for v in row])) for row in rows]

            with gzip.open(archive_file, "wt", encoding="utf-8") as f:
                json.dump(data, f, default=str)

            archive_files.append(str(archive_file))
            total_archived += len(rows)
            batch_num += 1
            offset += batch_size

            logger.info(f"Archived batch {batch_num}: {len(rows)} records to {archive_file}")

        # Upload to S3 if configured
        if S3_BUCKET and HAS_BOTO3:
            for archive_file in archive_files:
                upload_to_s3(archive_file, table_name)

        logger.info(f"Completed archiving {table_name}: {total_archived} records")

        return {
            "table": table_name,
            "archived": total_archived,
            "files": archive_files
        }

    finally:
        session.close()


def serialize_value(value: Any) -> Any:
    """Serialize a database value for JSON."""
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def upload_to_s3(local_path: str, table_name: str) -> bool:
    """Upload archive file to S3."""
    if not HAS_BOTO3:
        logger.warning("boto3 not installed, skipping S3 upload")
        return False

    try:
        s3 = boto3.client("s3")
        s3_key = f"{S3_PREFIX}/{table_name}/{Path(local_path).name}"

        s3.upload_file(
            local_path,
            S3_BUCKET,
            s3_key,
            ExtraArgs={
                "StorageClass": "GLACIER",
                "Metadata": {
                    "source": "tensor-portfolio",
                    "table": table_name,
                    "archived_at": datetime.now().isoformat()
                }
            }
        )

        logger.info(f"Uploaded to S3: s3://{S3_BUCKET}/{s3_key}")
        return True

    except Exception as e:
        logger.error(f"S3 upload failed: {e}")
        return False


def delete_archived_data(
    table_name: str,
    date_column: str,
    cutoff_date: datetime,
    batch_size: int = 5000
) -> int:
    """
    Delete archived data from database.

    Only call this after verifying archives exist!
    """
    logger.info(f"Deleting archived {table_name} data older than {cutoff_date}")

    session = get_session()
    total_deleted = 0

    try:
        while True:
            delete_query = text(f"""
                DELETE FROM {table_name}
                WHERE ctid IN (
                    SELECT ctid FROM {table_name}
                    WHERE {date_column} < :cutoff_date
                    LIMIT :batch_size
                )
            """)

            result = session.execute(
                delete_query,
                {"cutoff_date": cutoff_date, "batch_size": batch_size}
            )

            deleted = result.rowcount
            if deleted == 0:
                break

            session.commit()
            total_deleted += deleted
            logger.info(f"Deleted batch: {deleted} records from {table_name}")

        logger.info(f"Total deleted from {table_name}: {total_deleted}")
        return total_deleted

    except Exception as e:
        session.rollback()
        logger.error(f"Delete failed: {e}")
        raise
    finally:
        session.close()


# =============================================================================
# GDPR Compliance Functions
# =============================================================================

def gdpr_delete_user(user_id: str, hard_delete: bool = False) -> Dict[str, Any]:
    """
    GDPR-compliant user data deletion.

    Args:
        user_id: UUID of user to delete
        hard_delete: If True, permanently delete; if False, anonymize

    Returns:
        Summary of deletion actions
    """
    logger.info(f"Processing GDPR deletion request for user: {user_id}")

    session = get_session()
    actions = []

    try:
        if hard_delete:
            # Permanent deletion
            tables_to_clear = [
                ("audit_logs", "user_id"),
                ("optimization_runs", "portfolio_id", "portfolios"),
                ("trades", "portfolio_id", "portfolios"),
                ("tax_lots", "portfolio_id", "portfolios"),
                ("holdings", "portfolio_id", "portfolios"),
                ("portfolios", "user_id"),
                ("broker_connections", "user_id"),
            ]

            # Get user's portfolio IDs first
            portfolio_query = text("SELECT id FROM portfolios WHERE user_id = :user_id")
            portfolio_ids = [row[0] for row in session.execute(portfolio_query, {"user_id": user_id})]

            for table_info in tables_to_clear:
                table = table_info[0]
                column = table_info[1]

                if len(table_info) > 2:
                    # Delete by portfolio_id
                    for portfolio_id in portfolio_ids:
                        delete_query = text(f"DELETE FROM {table} WHERE {column} = :id")
                        result = session.execute(delete_query, {"id": portfolio_id})
                        actions.append({"table": table, "deleted": result.rowcount})
                else:
                    delete_query = text(f"DELETE FROM {table} WHERE {column} = :user_id")
                    result = session.execute(delete_query, {"user_id": user_id})
                    actions.append({"table": table, "deleted": result.rowcount})

            # Delete user record
            delete_user = text("DELETE FROM users WHERE id = :user_id")
            result = session.execute(delete_user, {"user_id": user_id})
            actions.append({"table": "users", "deleted": result.rowcount})

        else:
            # Anonymization (soft delete)
            anonymize_user = text("""
                UPDATE users SET
                    email = 'deleted_' || id || '@deleted.local',
                    hashed_password = 'DELETED',
                    full_name = 'Deleted User',
                    pan_encrypted = NULL,
                    phone_encrypted = NULL,
                    is_active = false,
                    updated_at = NOW()
                WHERE id = :user_id
            """)
            session.execute(anonymize_user, {"user_id": user_id})
            actions.append({"action": "anonymized", "user_id": user_id})

            # Clear broker connections
            clear_broker = text("""
                UPDATE broker_connections SET
                    access_token_encrypted = 'DELETED',
                    refresh_token_encrypted = NULL,
                    is_active = false
                WHERE user_id = :user_id
            """)
            session.execute(clear_broker, {"user_id": user_id})
            actions.append({"action": "cleared_broker_tokens", "user_id": user_id})

        session.commit()

        # Log GDPR action
        log_gdpr_action(user_id, "delete" if hard_delete else "anonymize", actions)

        logger.info(f"GDPR deletion completed for user: {user_id}")
        return {"user_id": user_id, "hard_delete": hard_delete, "actions": actions}

    except Exception as e:
        session.rollback()
        logger.error(f"GDPR deletion failed: {e}")
        raise
    finally:
        session.close()


def log_gdpr_action(user_id: str, action: str, details: List[Dict]) -> None:
    """Log GDPR compliance action for audit purposes."""
    gdpr_log = ARCHIVE_DIR / "gdpr_actions.jsonl"
    gdpr_log.parent.mkdir(parents=True, exist_ok=True)

    log_entry = {
        "timestamp": datetime.now().isoformat(),
        "user_id": user_id,
        "action": action,
        "details": details
    }

    with open(gdpr_log, "a") as f:
        f.write(json.dumps(log_entry) + "\n")


def export_user_data(user_id: str) -> Path:
    """
    Export all user data for GDPR data portability request.

    Returns path to exported file.
    """
    logger.info(f"Exporting data for user: {user_id}")

    session = get_session()
    export_dir = ARCHIVE_DIR / "exports" / user_id
    export_dir.mkdir(parents=True, exist_ok=True)

    export_data = {"exported_at": datetime.now().isoformat(), "user_id": user_id}

    try:
        # Export user profile
        user_query = text("""
            SELECT id, email, full_name, tax_slab, created_at, last_login_at
            FROM users WHERE id = :user_id
        """)
        user = session.execute(user_query, {"user_id": user_id}).fetchone()
        if user:
            export_data["profile"] = dict(user._mapping)

        # Export portfolios
        portfolio_query = text("""
            SELECT id, name, description, risk_tolerance, created_at
            FROM portfolios WHERE user_id = :user_id
        """)
        portfolios = session.execute(portfolio_query, {"user_id": user_id}).fetchall()
        export_data["portfolios"] = [dict(p._mapping) for p in portfolios]

        # Export holdings
        for portfolio in portfolios:
            holdings_query = text("""
                SELECT h.*, s.symbol, s.name as security_name
                FROM holdings h
                JOIN securities s ON h.security_id = s.id
                WHERE h.portfolio_id = :portfolio_id
            """)
            holdings = session.execute(holdings_query, {"portfolio_id": portfolio[0]}).fetchall()
            export_data.setdefault("holdings", []).extend([dict(h._mapping) for h in holdings])

        # Export trades
        for portfolio in portfolios:
            trades_query = text("""
                SELECT t.*, s.symbol, s.name as security_name
                FROM trades t
                JOIN securities s ON t.security_id = s.id
                WHERE t.portfolio_id = :portfolio_id
            """)
            trades = session.execute(trades_query, {"portfolio_id": portfolio[0]}).fetchall()
            export_data.setdefault("trades", []).extend([dict(t._mapping) for t in trades])

        # Write export file
        export_file = export_dir / f"user_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(export_file, "w") as f:
            json.dump(export_data, f, default=str, indent=2)

        logger.info(f"User data exported to: {export_file}")
        return export_file

    finally:
        session.close()


# =============================================================================
# Reporting Functions
# =============================================================================

def generate_retention_report() -> Dict[str, Any]:
    """Generate data retention compliance report."""
    logger.info("Generating retention report...")

    session = get_session()
    report = {
        "generated_at": datetime.now().isoformat(),
        "tables": []
    }

    try:
        for table, retention_days in RETENTION_POLICIES.items():
            cutoff_date = datetime.now() - timedelta(days=retention_days)

            # Get date column for table
            date_column_map = {
                "audit_logs": "created_at",
                "optimization_runs": "created_at",
                "trades": "trade_date",
                "tax_lots": "purchase_date",
                "prices": "date",
                "factor_returns": "date",
                "fii_dii_flows": "date",
                "market_regime_states": "date",
            }

            date_column = date_column_map.get(table, "created_at")

            # Count records
            total_query = text(f"SELECT COUNT(*) FROM {table}")
            total = session.execute(total_query).scalar()

            old_query = text(f"SELECT COUNT(*) FROM {table} WHERE {date_column} < :cutoff")
            old_records = session.execute(old_query, {"cutoff": cutoff_date}).scalar()

            # Get date range
            range_query = text(f"SELECT MIN({date_column}), MAX({date_column}) FROM {table}")
            date_range = session.execute(range_query).fetchone()

            report["tables"].append({
                "table": table,
                "retention_days": retention_days,
                "cutoff_date": cutoff_date.isoformat(),
                "total_records": total,
                "records_past_retention": old_records,
                "oldest_record": str(date_range[0]) if date_range[0] else None,
                "newest_record": str(date_range[1]) if date_range[1] else None,
            })

        # Save report
        report_file = ARCHIVE_DIR / "reports" / f"retention_report_{datetime.now().strftime('%Y%m%d')}.json"
        report_file.parent.mkdir(parents=True, exist_ok=True)

        with open(report_file, "w") as f:
            json.dump(report, f, indent=2)

        logger.info(f"Retention report saved to: {report_file}")
        return report

    finally:
        session.close()


# =============================================================================
# Main
# =============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Tensor Portfolio Data Retention and Archival"
    )
    parser.add_argument(
        "--action",
        choices=["archive", "delete", "gdpr-delete", "gdpr-export", "report", "all"],
        default="report",
        help="Action to perform"
    )
    parser.add_argument(
        "--table",
        help="Specific table to process"
    )
    parser.add_argument(
        "--user-id",
        help="User ID for GDPR actions"
    )
    parser.add_argument(
        "--hard-delete",
        action="store_true",
        help="Permanently delete data (GDPR)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without making changes"
    )

    args = parser.parse_args()

    # Create archive directory
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

    logger.info("=" * 60)
    logger.info("Tensor Portfolio Data Archival")
    logger.info("=" * 60)

    if args.action == "report":
        report = generate_retention_report()
        print(json.dumps(report, indent=2))

    elif args.action == "archive":
        tables = [args.table] if args.table else list(RETENTION_POLICIES.keys())

        for table in tables:
            retention_days = RETENTION_POLICIES.get(table, 365)
            cutoff_date = datetime.now() - timedelta(days=retention_days)

            date_column_map = {
                "audit_logs": "created_at",
                "optimization_runs": "created_at",
                "trades": "trade_date",
                "tax_lots": "purchase_date",
                "prices": "date",
                "factor_returns": "date",
                "fii_dii_flows": "date",
                "market_regime_states": "date",
            }

            date_column = date_column_map.get(table, "created_at")

            if args.dry_run:
                logger.info(f"Would archive {table} records older than {cutoff_date}")
            else:
                archive_table_data(table, date_column, cutoff_date)

    elif args.action == "delete":
        if not args.table:
            logger.error("--table required for delete action")
            sys.exit(1)

        retention_days = RETENTION_POLICIES.get(args.table, 365)
        cutoff_date = datetime.now() - timedelta(days=retention_days)

        date_column_map = {
            "audit_logs": "created_at",
            "optimization_runs": "created_at",
            "trades": "trade_date",
            "tax_lots": "purchase_date",
            "prices": "date",
            "factor_returns": "date",
            "fii_dii_flows": "date",
            "market_regime_states": "date",
        }

        date_column = date_column_map.get(args.table, "created_at")

        if args.dry_run:
            logger.info(f"Would delete {args.table} records older than {cutoff_date}")
        else:
            delete_archived_data(args.table, date_column, cutoff_date)

    elif args.action == "gdpr-delete":
        if not args.user_id:
            logger.error("--user-id required for GDPR deletion")
            sys.exit(1)

        if args.dry_run:
            logger.info(f"Would {'hard delete' if args.hard_delete else 'anonymize'} user {args.user_id}")
        else:
            result = gdpr_delete_user(args.user_id, hard_delete=args.hard_delete)
            print(json.dumps(result, indent=2, default=str))

    elif args.action == "gdpr-export":
        if not args.user_id:
            logger.error("--user-id required for GDPR export")
            sys.exit(1)

        export_file = export_user_data(args.user_id)
        print(f"Data exported to: {export_file}")

    elif args.action == "all":
        # Generate report
        generate_retention_report()

        # Archive old data
        for table, retention_days in RETENTION_POLICIES.items():
            cutoff_date = datetime.now() - timedelta(days=retention_days)
            date_column_map = {
                "audit_logs": "created_at",
                "optimization_runs": "created_at",
                "trades": "trade_date",
                "tax_lots": "purchase_date",
                "prices": "date",
                "factor_returns": "date",
                "fii_dii_flows": "date",
                "market_regime_states": "date",
            }
            date_column = date_column_map.get(table, "created_at")

            if not args.dry_run:
                archive_table_data(table, date_column, cutoff_date)

    logger.info("Archival process completed")


if __name__ == "__main__":
    main()
