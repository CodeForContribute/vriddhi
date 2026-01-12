#!/bin/bash
# =============================================================================
# Tensor Portfolio - Database Restore Script
#
# Restores PostgreSQL database from backup with:
# - Full restore from pg_dump
# - Point-in-time recovery using WAL
# - Selective table restore
# - Pre-restore validation
# - Post-restore verification
#
# Usage: ./restore_database.sh <backup_file> [options]
# =============================================================================

set -euo pipefail

# =============================================================================
# Configuration
# =============================================================================

# Database settings
DB_HOST="${POSTGRES_HOST:-localhost}"
DB_PORT="${POSTGRES_PORT:-5432}"
DB_NAME="${POSTGRES_DB:-tensor_portfolio}"
DB_USER="${POSTGRES_USER:-tensor}"
PGPASSWORD="${POSTGRES_PASSWORD:-}"
export PGPASSWORD

# Backup settings
BACKUP_DIR="${BACKUP_DIR:-/var/backups/tensor-portfolio}"
WAL_ARCHIVE_DIR="${WAL_ARCHIVE_DIR:-${BACKUP_DIR}/wal}"

# Logging
LOG_FILE="${BACKUP_DIR}/restore.log"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

# Restore options
PARALLEL_JOBS="${RESTORE_PARALLEL_JOBS:-4}"
TARGET_DB="${TARGET_DB:-}"

# =============================================================================
# Helper Functions
# =============================================================================

log() {
    local level="$1"
    local message="$2"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo "[$timestamp] [$level] $message" | tee -a "$LOG_FILE"
}

log_info() { log "INFO" "$1"; }
log_warn() { log "WARN" "$1"; }
log_error() { log "ERROR" "$1"; }

confirm() {
    local message="$1"
    read -p "$message [y/N]: " response
    case "$response" in
        [yY][eE][sS]|[yY]) return 0 ;;
        *) return 1 ;;
    esac
}

check_prerequisites() {
    log_info "Checking prerequisites..."

    # Check pg_restore is available
    if ! command -v pg_restore &> /dev/null; then
        log_error "pg_restore not found. Please install PostgreSQL client tools."
        exit 1
    fi

    # Check psql is available
    if ! command -v psql &> /dev/null; then
        log_error "psql not found. Please install PostgreSQL client tools."
        exit 1
    fi

    # Check database connectivity
    if ! psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d postgres -c '\q' 2>/dev/null; then
        log_error "Cannot connect to PostgreSQL server at ${DB_HOST}:${DB_PORT}"
        exit 1
    fi

    log_info "Prerequisites check passed"
}

verify_backup_file() {
    local backup_file="$1"

    if [[ ! -f "$backup_file" ]]; then
        log_error "Backup file not found: $backup_file"
        exit 1
    fi

    local file_size=$(stat -f%z "$backup_file" 2>/dev/null || stat -c%s "$backup_file" 2>/dev/null)
    if [[ "$file_size" -lt 1000 ]]; then
        log_error "Backup file appears to be empty or too small: $file_size bytes"
        exit 1
    fi

    # Verify custom format backup
    if [[ "$backup_file" == *.dump ]]; then
        if ! pg_restore -l "$backup_file" > /dev/null 2>&1; then
            log_error "Backup file appears to be corrupted"
            exit 1
        fi
    fi

    # Verify gzip file
    if [[ "$backup_file" == *.gz ]]; then
        if ! gzip -t "$backup_file" 2>/dev/null; then
            log_error "Compressed backup file is corrupted"
            exit 1
        fi
    fi

    log_info "Backup file verified: $backup_file"
}

list_backup_contents() {
    local backup_file="$1"

    log_info "Listing backup contents..."

    if [[ "$backup_file" == *.dump ]]; then
        pg_restore -l "$backup_file" | head -50
    elif [[ "$backup_file" == *.sql.gz ]]; then
        zcat "$backup_file" | head -100
    elif [[ "$backup_file" == *.sql ]]; then
        head -100 "$backup_file"
    fi
}

create_restore_database() {
    local target_db="$1"

    log_info "Creating restore target database: $target_db"

    # Drop existing database if it exists
    psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d postgres <<EOF
SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '$target_db';
DROP DATABASE IF EXISTS "$target_db";
CREATE DATABASE "$target_db" WITH OWNER = '$DB_USER' ENCODING = 'UTF8';
EOF

    # Enable required extensions
    psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$target_db" <<EOF
CREATE EXTENSION IF NOT EXISTS timescaledb;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS pgcrypto;
EOF

    log_info "Database created: $target_db"
}

# =============================================================================
# Restore Functions
# =============================================================================

restore_full() {
    local backup_file="$1"
    local target_db="${TARGET_DB:-${DB_NAME}_restored_${TIMESTAMP}}"

    log_info "Starting full database restore..."
    log_info "Backup file: $backup_file"
    log_info "Target database: $target_db"

    # Verify backup
    verify_backup_file "$backup_file"

    # Confirm restore
    if ! confirm "This will create database '$target_db'. Continue?"; then
        log_info "Restore cancelled by user"
        exit 0
    fi

    # Create target database
    create_restore_database "$target_db"

    # Record start time
    local start_time=$(date +%s)

    # Perform restore
    if [[ "$backup_file" == *.dump ]]; then
        pg_restore \
            -h "$DB_HOST" \
            -p "$DB_PORT" \
            -U "$DB_USER" \
            -d "$target_db" \
            -j "$PARALLEL_JOBS" \
            --no-owner \
            --no-privileges \
            --verbose \
            "$backup_file" \
            2>&1 | tee -a "$LOG_FILE"
    elif [[ "$backup_file" == *.sql.gz ]]; then
        zcat "$backup_file" | psql \
            -h "$DB_HOST" \
            -p "$DB_PORT" \
            -U "$DB_USER" \
            -d "$target_db" \
            2>&1 | tee -a "$LOG_FILE"
    elif [[ "$backup_file" == *.sql ]]; then
        psql \
            -h "$DB_HOST" \
            -p "$DB_PORT" \
            -U "$DB_USER" \
            -d "$target_db" \
            -f "$backup_file" \
            2>&1 | tee -a "$LOG_FILE"
    fi

    # Calculate duration
    local end_time=$(date +%s)
    local duration=$((end_time - start_time))

    log_info "Restore completed in ${duration}s"

    # Run post-restore verification
    verify_restore "$target_db"

    log_info "========================================="
    log_info "Restore completed successfully!"
    log_info "Database: $target_db"
    log_info "Duration: ${duration}s"
    log_info "========================================="

    echo ""
    echo "To switch to the restored database:"
    echo "  1. Stop your application"
    echo "  2. Rename databases:"
    echo "     psql -c \"ALTER DATABASE $DB_NAME RENAME TO ${DB_NAME}_old\""
    echo "     psql -c \"ALTER DATABASE $target_db RENAME TO $DB_NAME\""
    echo "  3. Restart your application"
}

restore_table() {
    local backup_file="$1"
    local table_name="$2"
    local target_db="${TARGET_DB:-$DB_NAME}"

    log_info "Starting selective table restore..."
    log_info "Table: $table_name"

    verify_backup_file "$backup_file"

    if ! confirm "This will restore table '$table_name' to '$target_db'. Existing data will be replaced. Continue?"; then
        log_info "Restore cancelled by user"
        exit 0
    fi

    # Disable foreign key checks temporarily
    psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$target_db" <<EOF
BEGIN;
ALTER TABLE $table_name DISABLE TRIGGER ALL;
TRUNCATE TABLE $table_name CASCADE;
EOF

    # Restore specific table
    pg_restore \
        -h "$DB_HOST" \
        -p "$DB_PORT" \
        -U "$DB_USER" \
        -d "$target_db" \
        -t "$table_name" \
        --data-only \
        --no-owner \
        --no-privileges \
        "$backup_file" \
        2>&1 | tee -a "$LOG_FILE"

    # Re-enable triggers
    psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$target_db" <<EOF
ALTER TABLE $table_name ENABLE TRIGGER ALL;
COMMIT;
ANALYZE $table_name;
EOF

    log_info "Table restore completed: $table_name"
}

restore_pitr() {
    local backup_file="$1"
    local target_time="$2"
    local target_db="${TARGET_DB:-${DB_NAME}_pitr_${TIMESTAMP}}"

    log_info "Starting Point-in-Time Recovery..."
    log_info "Target time: $target_time"

    if [[ ! -d "$WAL_ARCHIVE_DIR" ]]; then
        log_error "WAL archive directory not found: $WAL_ARCHIVE_DIR"
        exit 1
    fi

    # This is a simplified PITR - full implementation requires PostgreSQL
    # recovery configuration
    log_warn "Full PITR requires PostgreSQL server configuration"
    log_info "Steps for manual PITR:"
    echo ""
    echo "1. Stop PostgreSQL server"
    echo "2. Restore base backup to data directory"
    echo "3. Create recovery.signal file"
    echo "4. Configure postgresql.conf:"
    echo "   restore_command = 'cp ${WAL_ARCHIVE_DIR}/%f %p'"
    echo "   recovery_target_time = '$target_time'"
    echo "5. Start PostgreSQL server"
    echo ""
}

verify_restore() {
    local target_db="$1"

    log_info "Verifying restored database..."

    # Count tables
    local table_count=$(psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$target_db" \
        -t -c "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'")

    # Check for essential tables
    local essential_tables=("users" "portfolios" "holdings" "trades" "securities" "prices")
    local missing_tables=()

    for table in "${essential_tables[@]}"; do
        if ! psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$target_db" \
            -t -c "SELECT 1 FROM information_schema.tables WHERE table_name = '$table'" | grep -q 1; then
            missing_tables+=("$table")
        fi
    done

    if [[ ${#missing_tables[@]} -gt 0 ]]; then
        log_warn "Missing tables: ${missing_tables[*]}"
    fi

    # Check row counts for key tables
    log_info "Row counts for key tables:"
    for table in "${essential_tables[@]}"; do
        local count=$(psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$target_db" \
            -t -c "SELECT count(*) FROM $table" 2>/dev/null || echo "N/A")
        log_info "  $table: $count rows"
    done

    # Check extensions
    local extensions=$(psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$target_db" \
        -t -c "SELECT extname FROM pg_extension")
    log_info "Installed extensions: $extensions"

    log_info "Verification completed"
}

# =============================================================================
# Main
# =============================================================================

show_usage() {
    echo "Usage: $0 <backup_file> [command] [options]"
    echo ""
    echo "Commands:"
    echo "  full              - Full database restore (default)"
    echo "  table <name>      - Restore specific table"
    echo "  pitr <timestamp>  - Point-in-time recovery"
    echo "  list              - List backup contents"
    echo "  verify            - Verify backup file"
    echo ""
    echo "Options:"
    echo "  --target-db <name>  - Target database name"
    echo "  --parallel <n>      - Number of parallel jobs (default: 4)"
    echo ""
    echo "Examples:"
    echo "  $0 /backups/db_full_20240115.dump"
    echo "  $0 /backups/db_full_20240115.dump table trades"
    echo "  $0 /backups/db_full_20240115.dump --target-db tensor_test"
    echo ""
    echo "Environment variables:"
    echo "  POSTGRES_HOST     - Database host (default: localhost)"
    echo "  POSTGRES_PORT     - Database port (default: 5432)"
    echo "  POSTGRES_DB       - Database name (default: tensor_portfolio)"
    echo "  POSTGRES_USER     - Database user (default: tensor)"
    echo "  POSTGRES_PASSWORD - Database password"
}

main() {
    if [[ $# -lt 1 ]]; then
        show_usage
        exit 1
    fi

    local backup_file="$1"
    shift

    # Parse options
    local command="full"
    while [[ $# -gt 0 ]]; do
        case "$1" in
            full|list|verify)
                command="$1"
                shift
                ;;
            table)
                command="table"
                shift
                TABLE_NAME="${1:-}"
                shift
                ;;
            pitr)
                command="pitr"
                shift
                TARGET_TIME="${1:-}"
                shift
                ;;
            --target-db)
                shift
                TARGET_DB="$1"
                shift
                ;;
            --parallel)
                shift
                PARALLEL_JOBS="$1"
                shift
                ;;
            --help|-h)
                show_usage
                exit 0
                ;;
            *)
                log_error "Unknown option: $1"
                show_usage
                exit 1
                ;;
        esac
    done

    # Create log directory
    mkdir -p "$(dirname "$LOG_FILE")"

    log_info "========================================="
    log_info "Tensor Portfolio Database Restore"
    log_info "========================================="

    check_prerequisites

    case "$command" in
        full)
            restore_full "$backup_file"
            ;;
        table)
            if [[ -z "$TABLE_NAME" ]]; then
                log_error "Table name required"
                exit 1
            fi
            restore_table "$backup_file" "$TABLE_NAME"
            ;;
        pitr)
            if [[ -z "$TARGET_TIME" ]]; then
                log_error "Target timestamp required for PITR"
                exit 1
            fi
            restore_pitr "$backup_file" "$TARGET_TIME"
            ;;
        list)
            list_backup_contents "$backup_file"
            ;;
        verify)
            verify_backup_file "$backup_file"
            log_info "Backup file is valid"
            ;;
    esac
}

main "$@"
