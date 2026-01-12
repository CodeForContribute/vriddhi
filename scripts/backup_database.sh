#!/bin/bash
# =============================================================================
# Tensor Portfolio - Database Backup Script
#
# Creates compressed backups of the PostgreSQL database with:
# - Full database dump (pg_dump)
# - WAL archiving for point-in-time recovery
# - Backup verification
# - Retention management
# - Optional upload to S3/GCS
#
# Usage: ./backup_database.sh [full|incremental|wal] [--upload]
# =============================================================================

set -euo pipefail

# =============================================================================
# Configuration
# =============================================================================

# Database settings (override via environment variables)
DB_HOST="${POSTGRES_HOST:-localhost}"
DB_PORT="${POSTGRES_PORT:-5432}"
DB_NAME="${POSTGRES_DB:-tensor_portfolio}"
DB_USER="${POSTGRES_USER:-tensor}"
PGPASSWORD="${POSTGRES_PASSWORD:-}"
export PGPASSWORD

# Backup settings
BACKUP_DIR="${BACKUP_DIR:-/var/backups/tensor-portfolio}"
BACKUP_RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-30}"
WAL_ARCHIVE_DIR="${WAL_ARCHIVE_DIR:-${BACKUP_DIR}/wal}"

# S3/Cloud settings
ENABLE_S3_UPLOAD="${ENABLE_S3_UPLOAD:-false}"
S3_BUCKET="${S3_BUCKET:-}"
S3_PREFIX="${S3_PREFIX:-tensor-portfolio/backups}"

# Notification settings
SLACK_WEBHOOK="${SLACK_WEBHOOK:-}"
EMAIL_RECIPIENT="${EMAIL_RECIPIENT:-}"

# Logging
LOG_FILE="${BACKUP_DIR}/backup.log"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
DATE_DIR=$(date +%Y/%m/%d)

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

send_notification() {
    local status="$1"
    local message="$2"

    # Slack notification
    if [[ -n "$SLACK_WEBHOOK" ]]; then
        local color="good"
        [[ "$status" == "error" ]] && color="danger"
        [[ "$status" == "warning" ]] && color="warning"

        curl -s -X POST "$SLACK_WEBHOOK" \
            -H 'Content-type: application/json' \
            -d "{\"attachments\":[{\"color\":\"$color\",\"title\":\"Database Backup: ${status^^}\",\"text\":\"$message\",\"footer\":\"Tensor Portfolio Backup\",\"ts\":$(date +%s)}]}" \
            > /dev/null 2>&1 || true
    fi

    # Email notification (requires mailx)
    if [[ -n "$EMAIL_RECIPIENT" ]] && command -v mail &> /dev/null; then
        echo "$message" | mail -s "Tensor Portfolio Backup: ${status^^}" "$EMAIL_RECIPIENT" || true
    fi
}

cleanup_old_backups() {
    log_info "Cleaning up backups older than ${BACKUP_RETENTION_DAYS} days..."

    find "$BACKUP_DIR" -name "*.sql.gz" -mtime +"$BACKUP_RETENTION_DAYS" -delete 2>/dev/null || true
    find "$BACKUP_DIR" -name "*.tar.gz" -mtime +"$BACKUP_RETENTION_DAYS" -delete 2>/dev/null || true
    find "$BACKUP_DIR" -name "*.dump" -mtime +"$BACKUP_RETENTION_DAYS" -delete 2>/dev/null || true

    # Clean empty date directories
    find "$BACKUP_DIR" -type d -empty -delete 2>/dev/null || true

    log_info "Cleanup completed"
}

get_backup_size() {
    local file="$1"
    if [[ -f "$file" ]]; then
        du -h "$file" | cut -f1
    else
        echo "0"
    fi
}

verify_backup() {
    local backup_file="$1"
    log_info "Verifying backup integrity..."

    # Check file exists and has content
    if [[ ! -f "$backup_file" ]]; then
        log_error "Backup file not found: $backup_file"
        return 1
    fi

    local file_size=$(stat -f%z "$backup_file" 2>/dev/null || stat -c%s "$backup_file" 2>/dev/null)
    if [[ "$file_size" -lt 1000 ]]; then
        log_error "Backup file too small: $file_size bytes"
        return 1
    fi

    # Verify gzip integrity if compressed
    if [[ "$backup_file" == *.gz ]]; then
        if ! gzip -t "$backup_file" 2>/dev/null; then
            log_error "Backup file is corrupted (gzip integrity check failed)"
            return 1
        fi
    fi

    # For custom format, verify with pg_restore
    if [[ "$backup_file" == *.dump ]]; then
        if ! pg_restore -l "$backup_file" > /dev/null 2>&1; then
            log_error "Backup file is corrupted (pg_restore check failed)"
            return 1
        fi
    fi

    log_info "Backup verification passed"
    return 0
}

upload_to_s3() {
    local backup_file="$1"
    local s3_path="s3://${S3_BUCKET}/${S3_PREFIX}/${DATE_DIR}/$(basename "$backup_file")"

    log_info "Uploading to S3: $s3_path"

    if command -v aws &> /dev/null; then
        aws s3 cp "$backup_file" "$s3_path" \
            --storage-class STANDARD_IA \
            --metadata "timestamp=${TIMESTAMP},database=${DB_NAME}" \
            2>&1 | tee -a "$LOG_FILE"

        if [[ ${PIPESTATUS[0]} -eq 0 ]]; then
            log_info "S3 upload completed successfully"
            return 0
        fi
    else
        log_warn "AWS CLI not available, skipping S3 upload"
    fi

    return 1
}

# =============================================================================
# Backup Functions
# =============================================================================

full_backup() {
    local backup_file="${BACKUP_DIR}/${DATE_DIR}/${DB_NAME}_full_${TIMESTAMP}.dump"
    local compressed_file="${backup_file}.gz"

    mkdir -p "$(dirname "$backup_file")"

    log_info "Starting full database backup..."
    log_info "Database: ${DB_HOST}:${DB_PORT}/${DB_NAME}"

    # Record start time
    local start_time=$(date +%s)

    # Perform backup using custom format (supports parallel restore)
    pg_dump \
        -h "$DB_HOST" \
        -p "$DB_PORT" \
        -U "$DB_USER" \
        -d "$DB_NAME" \
        -Fc \
        -Z 9 \
        --verbose \
        --lock-wait-timeout=300 \
        -f "$backup_file" \
        2>&1 | tee -a "$LOG_FILE"

    local dump_status=${PIPESTATUS[0]}

    if [[ $dump_status -ne 0 ]]; then
        log_error "pg_dump failed with exit code $dump_status"
        send_notification "error" "Full backup failed for ${DB_NAME}"
        return 1
    fi

    # Calculate duration
    local end_time=$(date +%s)
    local duration=$((end_time - start_time))
    local backup_size=$(get_backup_size "$backup_file")

    log_info "Backup completed in ${duration}s, size: ${backup_size}"

    # Verify backup
    if ! verify_backup "$backup_file"; then
        send_notification "error" "Backup verification failed for ${DB_NAME}"
        return 1
    fi

    # Upload to S3 if enabled
    if [[ "$ENABLE_S3_UPLOAD" == "true" ]]; then
        upload_to_s3 "$backup_file" || log_warn "S3 upload failed"
    fi

    # Create symlink to latest backup
    ln -sf "$backup_file" "${BACKUP_DIR}/latest_full.dump"

    send_notification "success" "Full backup completed for ${DB_NAME}. Size: ${backup_size}, Duration: ${duration}s"

    log_info "Full backup completed: $backup_file"
    echo "$backup_file"
}

schema_backup() {
    local backup_file="${BACKUP_DIR}/${DATE_DIR}/${DB_NAME}_schema_${TIMESTAMP}.sql.gz"

    mkdir -p "$(dirname "$backup_file")"

    log_info "Starting schema-only backup..."

    pg_dump \
        -h "$DB_HOST" \
        -p "$DB_PORT" \
        -U "$DB_USER" \
        -d "$DB_NAME" \
        --schema-only \
        --no-owner \
        --no-privileges \
        2>&1 | gzip > "$backup_file"

    if [[ ${PIPESTATUS[0]} -ne 0 ]]; then
        log_error "Schema backup failed"
        return 1
    fi

    log_info "Schema backup completed: $backup_file"
    echo "$backup_file"
}

data_backup() {
    local backup_file="${BACKUP_DIR}/${DATE_DIR}/${DB_NAME}_data_${TIMESTAMP}.sql.gz"

    mkdir -p "$(dirname "$backup_file")"

    log_info "Starting data-only backup..."

    pg_dump \
        -h "$DB_HOST" \
        -p "$DB_PORT" \
        -U "$DB_USER" \
        -d "$DB_NAME" \
        --data-only \
        --disable-triggers \
        2>&1 | gzip > "$backup_file"

    if [[ ${PIPESTATUS[0]} -ne 0 ]]; then
        log_error "Data backup failed"
        return 1
    fi

    log_info "Data backup completed: $backup_file"
    echo "$backup_file"
}

table_backup() {
    local table="$1"
    local backup_file="${BACKUP_DIR}/${DATE_DIR}/${DB_NAME}_${table}_${TIMESTAMP}.sql.gz"

    mkdir -p "$(dirname "$backup_file")"

    log_info "Starting backup of table: $table"

    pg_dump \
        -h "$DB_HOST" \
        -p "$DB_PORT" \
        -U "$DB_USER" \
        -d "$DB_NAME" \
        -t "$table" \
        2>&1 | gzip > "$backup_file"

    if [[ ${PIPESTATUS[0]} -ne 0 ]]; then
        log_error "Table backup failed: $table"
        return 1
    fi

    log_info "Table backup completed: $backup_file"
    echo "$backup_file"
}

wal_archive() {
    log_info "Setting up WAL archiving..."

    mkdir -p "$WAL_ARCHIVE_DIR"

    # This function is typically called by PostgreSQL's archive_command
    # Configure in postgresql.conf:
    # archive_mode = on
    # archive_command = '/path/to/backup_database.sh wal %p %f'

    local wal_path="$1"
    local wal_file="$2"

    if [[ -n "$wal_path" && -n "$wal_file" ]]; then
        cp "$wal_path" "${WAL_ARCHIVE_DIR}/${wal_file}"
        gzip "${WAL_ARCHIVE_DIR}/${wal_file}"
        log_info "Archived WAL file: $wal_file"
    fi
}

# =============================================================================
# Main
# =============================================================================

main() {
    local backup_type="${1:-full}"
    local upload_flag="${2:-}"

    # Enable S3 upload if flag is passed
    [[ "$upload_flag" == "--upload" ]] && ENABLE_S3_UPLOAD="true"

    # Create backup directory
    mkdir -p "$BACKUP_DIR"

    log_info "========================================="
    log_info "Tensor Portfolio Database Backup"
    log_info "========================================="
    log_info "Backup type: $backup_type"
    log_info "Timestamp: $TIMESTAMP"

    case "$backup_type" in
        full)
            full_backup
            cleanup_old_backups
            ;;
        schema)
            schema_backup
            ;;
        data)
            data_backup
            ;;
        table)
            if [[ -z "${3:-}" ]]; then
                log_error "Table name required for table backup"
                exit 1
            fi
            table_backup "$3"
            ;;
        wal)
            wal_archive "${2:-}" "${3:-}"
            ;;
        all)
            full_backup
            schema_backup
            cleanup_old_backups
            ;;
        *)
            echo "Usage: $0 [full|schema|data|table|wal|all] [--upload]"
            echo ""
            echo "Backup types:"
            echo "  full    - Complete database backup (default)"
            echo "  schema  - Schema only backup"
            echo "  data    - Data only backup"
            echo "  table   - Single table backup (requires table name)"
            echo "  wal     - WAL archiving (for PITR)"
            echo "  all     - Full + schema backups"
            echo ""
            echo "Options:"
            echo "  --upload  - Upload backup to S3"
            exit 1
            ;;
    esac

    log_info "Backup process completed"
}

main "$@"
