"""Add notification preferences, WebSocket sessions, report scheduling, and alert rules.

Revision ID: 003
Revises: 002
Create Date: 2026-01-23 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers
revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create enum types for notifications
    op.execute(
        "CREATE TYPE notificationchannel AS ENUM ('email', 'sms', 'push', 'in_app')"
    )
    op.execute(
        "CREATE TYPE notificationstatus AS ENUM "
        "('pending', 'sent', 'delivered', 'failed', 'bounced')"
    )
    op.execute(
        "CREATE TYPE notificationcategory AS ENUM "
        "('portfolio_alerts', 'tax_notifications', 'market_updates', 'price_alerts', "
        "'risk_alerts', 'security', 'system')"
    )
    op.execute(
        "CREATE TYPE alertruletype AS ENUM "
        "('price_above', 'price_below', 'price_change_pct', 'portfolio_drift', "
        "'var_breach', 'tax_loss_opportunity', 'stcg_to_ltcg')"
    )
    op.execute(
        "CREATE TYPE reporttype AS ENUM "
        "('performance', 'tax', 'factor_exposure', 'holdings', 'transactions')"
    )
    op.execute(
        "CREATE TYPE reportstatus AS ENUM "
        "('pending', 'generating', 'completed', 'failed')"
    )
    op.execute(
        "CREATE TYPE reportformat AS ENUM "
        "('pdf', 'html', 'csv', 'xlsx')"
    )

    # Notification preferences table
    op.create_table(
        "notification_preferences",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        # Global channel settings
        sa.Column("email_enabled", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("sms_enabled", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("push_enabled", sa.Boolean, nullable=False, server_default="true"),
        # Category preferences (JSONB for flexibility)
        sa.Column(
            "category_preferences",
            postgresql.JSONB,
            nullable=False,
            server_default='{}',
        ),
        # Quiet hours
        sa.Column("quiet_hours_enabled", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("quiet_hours_start", sa.String(5), nullable=False, server_default="22:00"),
        sa.Column("quiet_hours_end", sa.String(5), nullable=False, server_default="07:00"),
        sa.Column("timezone", sa.String(50), nullable=False, server_default="Asia/Kolkata"),
        # Digest settings
        sa.Column("email_digest", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("digest_frequency", sa.String(20), nullable=False, server_default="daily"),
        # Contact info (encrypted)
        sa.Column("phone_encrypted", sa.Text, nullable=True),
        # Timestamps
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_notification_preferences_user_id", "notification_preferences", ["user_id"])

    # Notification log table (delivery tracking)
    op.create_table(
        "notification_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "channel",
            postgresql.ENUM("email", "sms", "push", "in_app", name="notificationchannel", create_type=False),
            nullable=False,
        ),
        sa.Column(
            "category",
            postgresql.ENUM(
                "portfolio_alerts", "tax_notifications", "market_updates", "price_alerts",
                "risk_alerts", "security", "system",
                name="notificationcategory", create_type=False
            ),
            nullable=False,
        ),
        sa.Column("template_name", sa.String(100), nullable=True),
        sa.Column("subject", sa.String(255), nullable=True),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("recipient", sa.String(255), nullable=True),
        sa.Column(
            "status",
            postgresql.ENUM("pending", "sent", "delivered", "failed", "bounced", name="notificationstatus", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("retry_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("metadata", postgresql.JSONB, nullable=True),
        # External tracking
        sa.Column("provider_message_id", sa.String(255), nullable=True),
        # Timestamps
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_notification_logs_user_id", "notification_logs", ["user_id"])
    op.create_index("ix_notification_logs_created_at", "notification_logs", ["created_at"])
    op.create_index("ix_notification_logs_status", "notification_logs", ["status"])

    # Alert rules table (user-defined alerts)
    op.create_table(
        "alert_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "portfolio_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("portfolios.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "security_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("securities.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column(
            "rule_type",
            postgresql.ENUM(
                "price_above", "price_below", "price_change_pct", "portfolio_drift",
                "var_breach", "tax_loss_opportunity", "stcg_to_ltcg",
                name="alertruletype", create_type=False
            ),
            nullable=False,
        ),
        # Rule parameters (thresholds, etc.)
        sa.Column("parameters", postgresql.JSONB, nullable=False, server_default='{}'),
        # Delivery channels for this alert
        sa.Column("channels", postgresql.ARRAY(sa.String(10)), nullable=False, server_default='{"push"}'),
        # State
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("is_triggered", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("last_triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("trigger_count", sa.Integer, nullable=False, server_default="0"),
        # Cooldown to avoid spam
        sa.Column("cooldown_minutes", sa.Integer, nullable=False, server_default="60"),
        # Timestamps
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_alert_rules_user_id", "alert_rules", ["user_id"])
    op.create_index("ix_alert_rules_active", "alert_rules", ["is_active", "rule_type"])

    # WebSocket sessions table
    op.create_table(
        "websocket_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=True,  # Anonymous connections for price streaming
        ),
        sa.Column("connection_id", sa.String(100), nullable=False, unique=True),
        sa.Column("client_ip", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.Text, nullable=True),
        # Subscriptions as array of channel names
        sa.Column("subscriptions", postgresql.ARRAY(sa.String(100)), nullable=False, server_default='{}'),
        # State
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        # Timestamps
        sa.Column(
            "connected_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("disconnected_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_websocket_sessions_user_id", "websocket_sessions", ["user_id"])
    op.create_index("ix_websocket_sessions_active", "websocket_sessions", ["is_active"])

    # Report generation table
    op.create_table(
        "reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "portfolio_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("portfolios.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "report_type",
            postgresql.ENUM(
                "performance", "tax", "factor_exposure", "holdings", "transactions",
                name="reporttype", create_type=False
            ),
            nullable=False,
        ),
        sa.Column(
            "format",
            postgresql.ENUM("pdf", "html", "csv", "xlsx", name="reportformat", create_type=False),
            nullable=False,
            server_default="pdf",
        ),
        sa.Column(
            "status",
            postgresql.ENUM("pending", "generating", "completed", "failed", name="reportstatus", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        # Report parameters (date range, filters, etc.)
        sa.Column("parameters", postgresql.JSONB, nullable=False, server_default='{}'),
        # Output
        sa.Column("file_path", sa.Text, nullable=True),
        sa.Column("file_size_bytes", sa.BigInteger, nullable=True),
        sa.Column("download_url", sa.Text, nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        # Error tracking
        sa.Column("error_message", sa.Text, nullable=True),
        # Timestamps
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_reports_user_id", "reports", ["user_id"])
    op.create_index("ix_reports_portfolio_id", "reports", ["portfolio_id"])
    op.create_index("ix_reports_status", "reports", ["status"])

    # Scheduled reports table
    op.create_table(
        "scheduled_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "portfolio_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("portfolios.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column(
            "report_type",
            postgresql.ENUM(
                "performance", "tax", "factor_exposure", "holdings", "transactions",
                name="reporttype", create_type=False
            ),
            nullable=False,
        ),
        sa.Column(
            "format",
            postgresql.ENUM("pdf", "html", "csv", "xlsx", name="reportformat", create_type=False),
            nullable=False,
            server_default="pdf",
        ),
        # Schedule (cron-like)
        sa.Column("schedule_type", sa.String(20), nullable=False),  # daily, weekly, monthly
        sa.Column("schedule_day", sa.Integer, nullable=True),  # day of week (0-6) or month (1-31)
        sa.Column("schedule_time", sa.String(5), nullable=False, server_default="09:00"),
        # Report parameters
        sa.Column("parameters", postgresql.JSONB, nullable=False, server_default='{}'),
        # Delivery
        sa.Column("email_recipients", postgresql.ARRAY(sa.String(255)), nullable=False, server_default='{}'),
        # State
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("run_count", sa.Integer, nullable=False, server_default="0"),
        # Timestamps
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_scheduled_reports_user_id", "scheduled_reports", ["user_id"])
    op.create_index("ix_scheduled_reports_next_run", "scheduled_reports", ["next_run_at", "is_active"])

    # In-app notifications table (persistent storage for in-app notifications)
    op.create_table(
        "notifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "category",
            postgresql.ENUM(
                "portfolio_alerts", "tax_notifications", "market_updates", "price_alerts",
                "risk_alerts", "security", "system",
                name="notificationcategory", create_type=False
            ),
            nullable=False,
        ),
        sa.Column("priority", sa.String(20), nullable=False, server_default="medium"),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("action_url", sa.Text, nullable=True),
        sa.Column("metadata", postgresql.JSONB, nullable=True),
        # State
        sa.Column("is_read", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_archived", sa.Boolean, nullable=False, server_default="false"),
        # Timestamps
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
    op.create_index("ix_notifications_user_unread", "notifications", ["user_id", "is_read"])
    op.create_index("ix_notifications_created_at", "notifications", ["created_at"])


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table("notifications")
    op.drop_table("scheduled_reports")
    op.drop_table("reports")
    op.drop_table("websocket_sessions")
    op.drop_table("alert_rules")
    op.drop_table("notification_logs")
    op.drop_table("notification_preferences")

    # Drop enum types
    op.execute("DROP TYPE IF EXISTS reportformat")
    op.execute("DROP TYPE IF EXISTS reportstatus")
    op.execute("DROP TYPE IF EXISTS reporttype")
    op.execute("DROP TYPE IF EXISTS alertruletype")
    op.execute("DROP TYPE IF EXISTS notificationcategory")
    op.execute("DROP TYPE IF EXISTS notificationstatus")
    op.execute("DROP TYPE IF EXISTS notificationchannel")
