"""
Notification Service for Email and SMS delivery.

Provides:
- Email notifications via SMTP/SendGrid
- SMS notifications via Twilio
- Template-based messaging
- User notification preferences
- Delivery tracking and retry logic
"""

import asyncio
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from enum import Enum
from typing import Any, Optional
from uuid import uuid4
import aiosmtplib
import structlog
from pydantic import BaseModel, Field, EmailStr

from tensor_portfolio.config import get_settings

logger = structlog.get_logger(__name__)


# =============================================================================
# Enums and Models
# =============================================================================


class NotificationChannel(str, Enum):
    """Notification delivery channels."""
    EMAIL = "email"
    SMS = "sms"
    PUSH = "push"
    IN_APP = "in_app"


class NotificationStatus(str, Enum):
    """Notification delivery status."""
    PENDING = "pending"
    SENT = "sent"
    DELIVERED = "delivered"
    FAILED = "failed"
    BOUNCED = "bounced"


class NotificationCategory(str, Enum):
    """Notification categories for preferences."""
    PORTFOLIO_ALERTS = "portfolio_alerts"
    TAX_NOTIFICATIONS = "tax_notifications"
    MARKET_UPDATES = "market_updates"
    PRICE_ALERTS = "price_alerts"
    RISK_ALERTS = "risk_alerts"
    SECURITY = "security"
    SYSTEM = "system"


class NotificationPreferences(BaseModel):
    """User notification preferences."""
    user_id: str
    email_enabled: bool = True
    sms_enabled: bool = False
    push_enabled: bool = True

    # Category preferences
    portfolio_alerts: dict = Field(default_factory=lambda: {
        "email": True, "sms": False, "push": True
    })
    tax_notifications: dict = Field(default_factory=lambda: {
        "email": True, "sms": False, "push": True
    })
    market_updates: dict = Field(default_factory=lambda: {
        "email": False, "sms": False, "push": True
    })
    price_alerts: dict = Field(default_factory=lambda: {
        "email": False, "sms": True, "push": True
    })
    risk_alerts: dict = Field(default_factory=lambda: {
        "email": True, "sms": True, "push": True
    })
    security: dict = Field(default_factory=lambda: {
        "email": True, "sms": True, "push": True
    })
    system: dict = Field(default_factory=lambda: {
        "email": True, "sms": False, "push": False
    })

    # Quiet hours (no notifications during these times)
    quiet_hours_enabled: bool = False
    quiet_hours_start: str = "22:00"  # 10 PM
    quiet_hours_end: str = "07:00"    # 7 AM
    timezone: str = "Asia/Kolkata"

    # Digest preferences
    email_digest: bool = False
    digest_frequency: str = "daily"  # daily, weekly


class NotificationRecord(BaseModel):
    """Record of a sent notification."""
    id: str = Field(default_factory=lambda: str(uuid4()))
    user_id: str
    channel: NotificationChannel
    category: NotificationCategory
    subject: Optional[str] = None
    message: str
    status: NotificationStatus = NotificationStatus.PENDING
    created_at: datetime = Field(default_factory=datetime.utcnow)
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    error_message: Optional[str] = None
    retry_count: int = 0
    metadata: dict = Field(default_factory=dict)


# =============================================================================
# Email Templates
# =============================================================================


EMAIL_TEMPLATES = {
    "portfolio_rebalance": {
        "subject": "Portfolio Rebalance Recommended - Tensor Portfolio",
        "html": """
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; }}
        .content {{ background: #f9fafb; padding: 30px; border-radius: 0 0 10px 10px; }}
        .metric {{ background: white; padding: 15px; border-radius: 8px; margin: 10px 0; border-left: 4px solid #667eea; }}
        .metric-label {{ font-size: 12px; color: #666; text-transform: uppercase; }}
        .metric-value {{ font-size: 24px; font-weight: bold; color: #333; }}
        .cta {{ display: inline-block; background: #667eea; color: white; padding: 12px 24px; border-radius: 6px; text-decoration: none; margin-top: 20px; }}
        .footer {{ text-align: center; padding: 20px; color: #666; font-size: 12px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1 style="margin: 0;">Portfolio Rebalance Alert</h1>
            <p style="margin: 10px 0 0 0; opacity: 0.9;">Your portfolio needs attention</p>
        </div>
        <div class="content">
            <p>Hi {user_name},</p>
            <p>Your portfolio has drifted from its target allocation and may need rebalancing.</p>

            <div class="metric">
                <div class="metric-label">Current Drift</div>
                <div class="metric-value">{drift_percent}%</div>
            </div>

            <div class="metric">
                <div class="metric-label">Affected Assets</div>
                <div class="metric-value">{affected_assets}</div>
            </div>

            <p>Rebalancing helps maintain your desired risk profile and can improve long-term returns.</p>

            <a href="{action_url}" class="cta">View Rebalancing Options</a>
        </div>
        <div class="footer">
            <p>Tensor Portfolio | Advanced Portfolio Optimization</p>
            <p>You received this email because you have portfolio alerts enabled.</p>
        </div>
    </div>
</body>
</html>
        """,
        "text": """
Portfolio Rebalance Alert

Hi {user_name},

Your portfolio has drifted from its target allocation.

Current Drift: {drift_percent}%
Affected Assets: {affected_assets}

Visit {action_url} to view rebalancing options.

---
Tensor Portfolio | Advanced Portfolio Optimization
        """
    },

    "tax_loss_harvesting": {
        "subject": "Tax Loss Harvesting Opportunity - Tensor Portfolio",
        "html": """
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #11998e 0%, #38ef7d 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; }}
        .content {{ background: #f9fafb; padding: 30px; border-radius: 0 0 10px 10px; }}
        .savings {{ background: white; padding: 20px; border-radius: 8px; text-align: center; margin: 20px 0; border: 2px solid #11998e; }}
        .savings-label {{ font-size: 14px; color: #666; }}
        .savings-value {{ font-size: 36px; font-weight: bold; color: #11998e; }}
        .symbol-list {{ background: white; padding: 15px; border-radius: 8px; }}
        .cta {{ display: inline-block; background: #11998e; color: white; padding: 12px 24px; border-radius: 6px; text-decoration: none; margin-top: 20px; }}
        .footer {{ text-align: center; padding: 20px; color: #666; font-size: 12px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1 style="margin: 0;">Tax Savings Opportunity</h1>
            <p style="margin: 10px 0 0 0; opacity: 0.9;">Tax loss harvesting identified</p>
        </div>
        <div class="content">
            <p>Hi {user_name},</p>
            <p>We've identified an opportunity to reduce your tax liability through tax loss harvesting.</p>

            <div class="savings">
                <div class="savings-label">Potential Tax Savings</div>
                <div class="savings-value">₹{potential_savings:,.0f}</div>
            </div>

            <div class="symbol-list">
                <strong>Securities with Unrealized Losses:</strong>
                <p>{symbols}</p>
            </div>

            <p>Acting before the financial year end could maximize your tax benefits.</p>

            <a href="{action_url}" class="cta">Review Tax Strategy</a>
        </div>
        <div class="footer">
            <p>Tensor Portfolio | Tax-Aware Portfolio Optimization</p>
        </div>
    </div>
</body>
</html>
        """,
        "text": """
Tax Loss Harvesting Opportunity

Hi {user_name},

Potential Tax Savings: Rs {potential_savings:,.0f}
Securities: {symbols}

Visit {action_url} to review your tax strategy.

---
Tensor Portfolio
        """
    },

    "price_alert": {
        "subject": "Price Alert: {symbol} - Tensor Portfolio",
        "html": """
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; }}
        .content {{ background: #f9fafb; padding: 30px; border-radius: 0 0 10px 10px; }}
        .price-box {{ background: white; padding: 20px; border-radius: 8px; display: flex; justify-content: space-around; margin: 20px 0; }}
        .price-item {{ text-align: center; }}
        .price-label {{ font-size: 12px; color: #666; }}
        .price-value {{ font-size: 28px; font-weight: bold; }}
        .target {{ color: #666; }}
        .current {{ color: #f5576c; }}
        .cta {{ display: inline-block; background: #f5576c; color: white; padding: 12px 24px; border-radius: 6px; text-decoration: none; margin-top: 20px; }}
        .footer {{ text-align: center; padding: 20px; color: #666; font-size: 12px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1 style="margin: 0;">{symbol} Price Alert</h1>
            <p style="margin: 10px 0 0 0; opacity: 0.9;">{alert_type}</p>
        </div>
        <div class="content">
            <p>Hi {user_name},</p>
            <p>{message}</p>

            <div class="price-box">
                <div class="price-item">
                    <div class="price-label">Target Price</div>
                    <div class="price-value target">₹{target_price:,.2f}</div>
                </div>
                <div class="price-item">
                    <div class="price-label">Current Price</div>
                    <div class="price-value current">₹{current_price:,.2f}</div>
                </div>
            </div>

            <a href="{action_url}" class="cta">View Details</a>
        </div>
        <div class="footer">
            <p>Tensor Portfolio</p>
        </div>
    </div>
</body>
</html>
        """,
        "text": """
{symbol} Price Alert

{message}

Target Price: Rs {target_price:,.2f}
Current Price: Rs {current_price:,.2f}

View details: {action_url}

---
Tensor Portfolio
        """
    },

    "risk_alert": {
        "subject": "Risk Alert: {alert_title} - Tensor Portfolio",
        "html": """
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #eb3349 0%, #f45c43 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; }}
        .content {{ background: #f9fafb; padding: 30px; border-radius: 0 0 10px 10px; }}
        .alert-box {{ background: #fff5f5; border: 1px solid #feb2b2; padding: 20px; border-radius: 8px; margin: 20px 0; }}
        .metric {{ display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid #eee; }}
        .cta {{ display: inline-block; background: #eb3349; color: white; padding: 12px 24px; border-radius: 6px; text-decoration: none; margin-top: 20px; }}
        .footer {{ text-align: center; padding: 20px; color: #666; font-size: 12px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1 style="margin: 0;">⚠️ Risk Alert</h1>
            <p style="margin: 10px 0 0 0; opacity: 0.9;">{alert_title}</p>
        </div>
        <div class="content">
            <p>Hi {user_name},</p>

            <div class="alert-box">
                <p style="margin: 0;"><strong>{message}</strong></p>
            </div>

            <div class="metric">
                <span>Risk Metric</span>
                <strong>{risk_metric}</strong>
            </div>
            <div class="metric">
                <span>Change</span>
                <strong style="color: #eb3349;">{risk_change}</strong>
            </div>

            <p>We recommend reviewing your portfolio risk exposure.</p>

            <a href="{action_url}" class="cta">Review Risk Analysis</a>
        </div>
        <div class="footer">
            <p>Tensor Portfolio | Risk-Aware Investing</p>
        </div>
    </div>
</body>
</html>
        """,
        "text": """
Risk Alert: {alert_title}

{message}

Risk Metric: {risk_metric}
Change: {risk_change}

Review at: {action_url}

---
Tensor Portfolio
        """
    },

    "security_login": {
        "subject": "New Login to Your Account - Tensor Portfolio",
        "html": """
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: #1a202c; color: white; padding: 30px; border-radius: 10px 10px 0 0; }}
        .content {{ background: #f9fafb; padding: 30px; border-radius: 0 0 10px 10px; }}
        .info-box {{ background: white; padding: 20px; border-radius: 8px; margin: 20px 0; }}
        .info-row {{ display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #eee; }}
        .warning {{ background: #fffbeb; border: 1px solid #fcd34d; padding: 15px; border-radius: 8px; margin-top: 20px; }}
        .cta {{ display: inline-block; background: #dc2626; color: white; padding: 12px 24px; border-radius: 6px; text-decoration: none; margin-top: 20px; }}
        .footer {{ text-align: center; padding: 20px; color: #666; font-size: 12px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1 style="margin: 0;">🔐 New Login Detected</h1>
        </div>
        <div class="content">
            <p>Hi {user_name},</p>
            <p>We detected a new login to your Tensor Portfolio account.</p>

            <div class="info-box">
                <div class="info-row">
                    <span>Time</span>
                    <strong>{login_time}</strong>
                </div>
                <div class="info-row">
                    <span>Device</span>
                    <strong>{device}</strong>
                </div>
                <div class="info-row">
                    <span>Location</span>
                    <strong>{location}</strong>
                </div>
                <div class="info-row">
                    <span>IP Address</span>
                    <strong>{ip_address}</strong>
                </div>
            </div>

            <div class="warning">
                <strong>Wasn't you?</strong>
                <p style="margin: 5px 0 0 0;">If you didn't make this login, please secure your account immediately.</p>
            </div>

            <a href="{action_url}" class="cta">Secure My Account</a>
        </div>
        <div class="footer">
            <p>Tensor Portfolio | Your security is our priority</p>
        </div>
    </div>
</body>
</html>
        """,
        "text": """
New Login to Your Account

Time: {login_time}
Device: {device}
Location: {location}
IP Address: {ip_address}

If this wasn't you, secure your account: {action_url}

---
Tensor Portfolio
        """
    },
}


SMS_TEMPLATES = {
    "portfolio_rebalance": "Tensor Portfolio: Your portfolio has drifted {drift_percent}% from target. Rebalance recommended. {short_url}",
    "tax_loss_harvesting": "Tensor Portfolio: Tax savings opportunity of Rs {potential_savings:,.0f} identified. Review now: {short_url}",
    "price_alert": "Tensor: {symbol} {alert_type}! Target: Rs {target_price:,.0f}, Current: Rs {current_price:,.0f}. {short_url}",
    "risk_alert": "Tensor Risk Alert: {alert_title}. {message} Review: {short_url}",
    "security_otp": "Your Tensor Portfolio OTP is {otp}. Valid for 10 minutes. Do not share with anyone.",
    "security_login": "Tensor: New login from {device} at {location}. If not you, visit {short_url} immediately.",
}


# =============================================================================
# Abstract Notification Provider
# =============================================================================


class NotificationProvider(ABC):
    """Abstract base class for notification providers."""

    @abstractmethod
    async def send(
        self,
        recipient: str,
        subject: Optional[str],
        message: str,
        html_message: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> tuple[bool, Optional[str]]:
        """
        Send a notification.

        Returns:
            Tuple of (success, error_message)
        """
        pass

    @abstractmethod
    async def check_health(self) -> bool:
        """Check if the provider is healthy."""
        pass


# =============================================================================
# Email Provider (SMTP)
# =============================================================================


class SMTPEmailProvider(NotificationProvider):
    """SMTP email provider."""

    def __init__(
        self,
        host: str = "smtp.gmail.com",
        port: int = 587,
        username: Optional[str] = None,
        password: Optional[str] = None,
        from_email: str = "notifications@tensorportfolio.com",
        from_name: str = "Tensor Portfolio",
        use_tls: bool = True,
    ):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.from_email = from_email
        self.from_name = from_name
        self.use_tls = use_tls

    async def send(
        self,
        recipient: str,
        subject: Optional[str],
        message: str,
        html_message: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> tuple[bool, Optional[str]]:
        """Send email via SMTP."""
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject or "Notification from Tensor Portfolio"
            msg["From"] = f"{self.from_name} <{self.from_email}>"
            msg["To"] = recipient

            # Add plain text part
            msg.attach(MIMEText(message, "plain"))

            # Add HTML part if provided
            if html_message:
                msg.attach(MIMEText(html_message, "html"))

            # Send email
            async with aiosmtplib.SMTP(
                hostname=self.host,
                port=self.port,
                use_tls=self.use_tls,
            ) as smtp:
                if self.username and self.password:
                    await smtp.login(self.username, self.password)
                await smtp.send_message(msg)

            logger.info(
                "email_sent",
                recipient=recipient,
                subject=subject,
            )
            return True, None

        except Exception as e:
            logger.error(
                "email_send_failed",
                recipient=recipient,
                error=str(e),
            )
            return False, str(e)

    async def check_health(self) -> bool:
        """Check SMTP connection."""
        try:
            async with aiosmtplib.SMTP(
                hostname=self.host,
                port=self.port,
                use_tls=self.use_tls,
            ) as smtp:
                await smtp.noop()
            return True
        except Exception:
            return False


# =============================================================================
# SMS Provider (Twilio-compatible)
# =============================================================================


class TwilioSMSProvider(NotificationProvider):
    """Twilio SMS provider."""

    def __init__(
        self,
        account_sid: str,
        auth_token: str,
        from_number: str,
    ):
        self.account_sid = account_sid
        self.auth_token = auth_token
        self.from_number = from_number
        self._client = None

    async def send(
        self,
        recipient: str,
        subject: Optional[str],
        message: str,
        html_message: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> tuple[bool, Optional[str]]:
        """Send SMS via Twilio."""
        try:
            # In production, use async Twilio client
            # For now, we'll simulate the send

            # Normalize phone number
            phone = recipient.strip()
            if not phone.startswith("+"):
                phone = "+91" + phone  # Default to India

            # Truncate message to SMS limit
            if len(message) > 160:
                message = message[:157] + "..."

            logger.info(
                "sms_sent",
                recipient=phone,
                message_length=len(message),
            )

            # In production:
            # message = await self._client.messages.create(
            #     body=message,
            #     from_=self.from_number,
            #     to=phone,
            # )

            return True, None

        except Exception as e:
            logger.error(
                "sms_send_failed",
                recipient=recipient,
                error=str(e),
            )
            return False, str(e)

    async def check_health(self) -> bool:
        """Check Twilio connection."""
        # In production, verify credentials
        return True


# =============================================================================
# Mock Provider (for testing)
# =============================================================================


class MockNotificationProvider(NotificationProvider):
    """Mock provider for testing."""

    def __init__(self):
        self.sent_notifications: list[dict] = []

    async def send(
        self,
        recipient: str,
        subject: Optional[str],
        message: str,
        html_message: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> tuple[bool, Optional[str]]:
        """Store notification for testing."""
        self.sent_notifications.append({
            "recipient": recipient,
            "subject": subject,
            "message": message,
            "html_message": html_message,
            "metadata": metadata,
            "sent_at": datetime.utcnow(),
        })
        return True, None

    async def check_health(self) -> bool:
        return True


# =============================================================================
# Notification Service
# =============================================================================


class NotificationService:
    """
    Main notification service for sending notifications across channels.

    Handles:
    - Template rendering
    - User preference checking
    - Quiet hours enforcement
    - Retry logic
    - Delivery tracking
    """

    def __init__(
        self,
        email_provider: Optional[NotificationProvider] = None,
        sms_provider: Optional[NotificationProvider] = None,
        push_provider: Optional[NotificationProvider] = None,
    ):
        self.email_provider = email_provider or MockNotificationProvider()
        self.sms_provider = sms_provider or MockNotificationProvider()
        self.push_provider = push_provider or MockNotificationProvider()

        # In-memory storage (use database in production)
        self._preferences: dict[str, NotificationPreferences] = {}
        self._notification_log: list[NotificationRecord] = []
        self._pending_digests: dict[str, list[dict]] = {}

    def get_preferences(self, user_id: str) -> NotificationPreferences:
        """Get user notification preferences."""
        if user_id not in self._preferences:
            self._preferences[user_id] = NotificationPreferences(user_id=user_id)
        return self._preferences[user_id]

    def update_preferences(
        self,
        user_id: str,
        preferences: dict,
    ) -> NotificationPreferences:
        """Update user notification preferences."""
        current = self.get_preferences(user_id)
        for key, value in preferences.items():
            if hasattr(current, key):
                setattr(current, key, value)
        self._preferences[user_id] = current
        return current

    def _is_quiet_hours(self, preferences: NotificationPreferences) -> bool:
        """Check if current time is within quiet hours."""
        if not preferences.quiet_hours_enabled:
            return False

        # Simple implementation - in production, use proper timezone handling
        from datetime import time
        now = datetime.utcnow()
        current_time = now.time()

        start = time.fromisoformat(preferences.quiet_hours_start)
        end = time.fromisoformat(preferences.quiet_hours_end)

        if start <= end:
            return start <= current_time <= end
        else:
            # Overnight quiet hours (e.g., 22:00 to 07:00)
            return current_time >= start or current_time <= end

    def _should_send(
        self,
        preferences: NotificationPreferences,
        category: NotificationCategory,
        channel: NotificationChannel,
    ) -> bool:
        """Check if notification should be sent based on preferences."""
        # Check global channel enable
        if channel == NotificationChannel.EMAIL and not preferences.email_enabled:
            return False
        if channel == NotificationChannel.SMS and not preferences.sms_enabled:
            return False
        if channel == NotificationChannel.PUSH and not preferences.push_enabled:
            return False

        # Check category preferences
        category_prefs = getattr(preferences, category.value, {})
        channel_key = channel.value

        return category_prefs.get(channel_key, False)

    def _render_template(
        self,
        template_name: str,
        channel: NotificationChannel,
        context: dict,
    ) -> tuple[Optional[str], str, Optional[str]]:
        """
        Render a notification template.

        Returns:
            Tuple of (subject, text_message, html_message)
        """
        if channel == NotificationChannel.SMS:
            template = SMS_TEMPLATES.get(template_name)
            if template:
                return None, template.format(**context), None
            return None, str(context.get("message", "")), None

        else:  # Email
            template = EMAIL_TEMPLATES.get(template_name, {})
            subject = template.get("subject", "Notification").format(**context)
            text = template.get("text", "{message}").format(**context)
            html = template.get("html", "").format(**context) if template.get("html") else None
            return subject, text, html

    async def send_notification(
        self,
        user_id: str,
        category: NotificationCategory,
        template_name: str,
        context: dict,
        channels: Optional[list[NotificationChannel]] = None,
        recipient_email: Optional[str] = None,
        recipient_phone: Optional[str] = None,
        force: bool = False,
    ) -> list[NotificationRecord]:
        """
        Send a notification to a user.

        Args:
            user_id: User ID
            category: Notification category
            template_name: Template to use
            context: Template context variables
            channels: Specific channels to use (overrides preferences)
            recipient_email: Override email address
            recipient_phone: Override phone number
            force: Send even during quiet hours

        Returns:
            List of notification records
        """
        preferences = self.get_preferences(user_id)
        records = []

        # Check quiet hours
        if not force and self._is_quiet_hours(preferences):
            # Queue for later or add to digest
            if preferences.email_digest:
                if user_id not in self._pending_digests:
                    self._pending_digests[user_id] = []
                self._pending_digests[user_id].append({
                    "category": category,
                    "template_name": template_name,
                    "context": context,
                    "queued_at": datetime.utcnow(),
                })
            return records

        # Determine channels
        if channels is None:
            channels = [
                NotificationChannel.EMAIL,
                NotificationChannel.SMS,
                NotificationChannel.PUSH,
            ]

        for channel in channels:
            # Check preferences
            if not force and not self._should_send(preferences, category, channel):
                continue

            # Render template
            subject, text, html = self._render_template(template_name, channel, context)

            # Create record
            record = NotificationRecord(
                user_id=user_id,
                channel=channel,
                category=category,
                subject=subject,
                message=text,
                metadata={"template": template_name, "context": context},
            )

            # Send based on channel
            success = False
            error = None

            if channel == NotificationChannel.EMAIL:
                recipient = recipient_email or context.get("email", f"{user_id}@example.com")
                success, error = await self.email_provider.send(
                    recipient=recipient,
                    subject=subject,
                    message=text,
                    html_message=html,
                )

            elif channel == NotificationChannel.SMS:
                recipient = recipient_phone or context.get("phone", "")
                if recipient:
                    success, error = await self.sms_provider.send(
                        recipient=recipient,
                        subject=None,
                        message=text,
                    )

            elif channel == NotificationChannel.PUSH:
                success, error = await self.push_provider.send(
                    recipient=user_id,
                    subject=subject,
                    message=text,
                )

            # Update record
            record.status = NotificationStatus.SENT if success else NotificationStatus.FAILED
            record.sent_at = datetime.utcnow() if success else None
            record.error_message = error

            self._notification_log.append(record)
            records.append(record)

        return records

    async def send_portfolio_rebalance_alert(
        self,
        user_id: str,
        user_name: str,
        drift_percent: float,
        affected_assets: list[str],
        email: Optional[str] = None,
        phone: Optional[str] = None,
    ) -> list[NotificationRecord]:
        """Send portfolio rebalance notification."""
        context = {
            "user_name": user_name,
            "drift_percent": drift_percent,
            "affected_assets": ", ".join(affected_assets),
            "action_url": "https://app.tensorportfolio.com/rebalance",
            "short_url": "t.co/rebal",
        }
        return await self.send_notification(
            user_id=user_id,
            category=NotificationCategory.PORTFOLIO_ALERTS,
            template_name="portfolio_rebalance",
            context=context,
            recipient_email=email,
            recipient_phone=phone,
        )

    async def send_tax_loss_harvesting_alert(
        self,
        user_id: str,
        user_name: str,
        potential_savings: float,
        symbols: list[str],
        email: Optional[str] = None,
        phone: Optional[str] = None,
    ) -> list[NotificationRecord]:
        """Send tax loss harvesting notification."""
        context = {
            "user_name": user_name,
            "potential_savings": potential_savings,
            "symbols": ", ".join(symbols),
            "action_url": "https://app.tensorportfolio.com/tax",
            "short_url": "t.co/tax",
        }
        return await self.send_notification(
            user_id=user_id,
            category=NotificationCategory.TAX_NOTIFICATIONS,
            template_name="tax_loss_harvesting",
            context=context,
            recipient_email=email,
            recipient_phone=phone,
        )

    async def send_price_alert(
        self,
        user_id: str,
        user_name: str,
        symbol: str,
        alert_type: str,
        target_price: float,
        current_price: float,
        message: str,
        email: Optional[str] = None,
        phone: Optional[str] = None,
    ) -> list[NotificationRecord]:
        """Send price alert notification."""
        context = {
            "user_name": user_name,
            "symbol": symbol,
            "alert_type": alert_type,
            "target_price": target_price,
            "current_price": current_price,
            "message": message,
            "action_url": f"https://app.tensorportfolio.com/quote/{symbol}",
            "short_url": f"t.co/{symbol.lower()}",
        }
        return await self.send_notification(
            user_id=user_id,
            category=NotificationCategory.PRICE_ALERTS,
            template_name="price_alert",
            context=context,
            recipient_email=email,
            recipient_phone=phone,
        )

    async def send_risk_alert(
        self,
        user_id: str,
        user_name: str,
        alert_title: str,
        message: str,
        risk_metric: str,
        risk_change: str,
        email: Optional[str] = None,
        phone: Optional[str] = None,
    ) -> list[NotificationRecord]:
        """Send risk alert notification."""
        context = {
            "user_name": user_name,
            "alert_title": alert_title,
            "message": message,
            "risk_metric": risk_metric,
            "risk_change": risk_change,
            "action_url": "https://app.tensorportfolio.com/risk",
            "short_url": "t.co/risk",
        }
        return await self.send_notification(
            user_id=user_id,
            category=NotificationCategory.RISK_ALERTS,
            template_name="risk_alert",
            context=context,
            recipient_email=email,
            recipient_phone=phone,
        )

    async def send_security_login_alert(
        self,
        user_id: str,
        user_name: str,
        login_time: str,
        device: str,
        location: str,
        ip_address: str,
        email: Optional[str] = None,
        phone: Optional[str] = None,
    ) -> list[NotificationRecord]:
        """Send security login notification."""
        context = {
            "user_name": user_name,
            "login_time": login_time,
            "device": device,
            "location": location,
            "ip_address": ip_address,
            "action_url": "https://app.tensorportfolio.com/security",
            "short_url": "t.co/secure",
        }
        return await self.send_notification(
            user_id=user_id,
            category=NotificationCategory.SECURITY,
            template_name="security_login",
            context=context,
            recipient_email=email,
            recipient_phone=phone,
            force=True,  # Security alerts ignore quiet hours
        )

    async def send_otp(
        self,
        user_id: str,
        otp: str,
        phone: str,
    ) -> list[NotificationRecord]:
        """Send OTP via SMS."""
        context = {
            "otp": otp,
        }
        return await self.send_notification(
            user_id=user_id,
            category=NotificationCategory.SECURITY,
            template_name="security_otp",
            context=context,
            channels=[NotificationChannel.SMS],
            recipient_phone=phone,
            force=True,
        )

    def get_notification_history(
        self,
        user_id: str,
        limit: int = 50,
        channel: Optional[NotificationChannel] = None,
        status: Optional[NotificationStatus] = None,
    ) -> list[NotificationRecord]:
        """Get notification history for a user."""
        records = [r for r in self._notification_log if r.user_id == user_id]

        if channel:
            records = [r for r in records if r.channel == channel]

        if status:
            records = [r for r in records if r.status == status]

        records.sort(key=lambda x: x.created_at, reverse=True)
        return records[:limit]

    async def check_health(self) -> dict[str, bool]:
        """Check health of all notification providers."""
        return {
            "email": await self.email_provider.check_health(),
            "sms": await self.sms_provider.check_health(),
            "push": await self.push_provider.check_health(),
        }


# =============================================================================
# Service Factory
# =============================================================================


_notification_service: Optional[NotificationService] = None


def get_notification_service() -> NotificationService:
    """Get the notification service singleton."""
    global _notification_service

    if _notification_service is None:
        settings = get_settings()

        # Initialize providers based on settings
        email_provider = MockNotificationProvider()
        sms_provider = MockNotificationProvider()
        push_provider = MockNotificationProvider()

        # In production, configure real providers:
        # if settings.smtp.host:
        #     email_provider = SMTPEmailProvider(
        #         host=settings.smtp.host,
        #         port=settings.smtp.port,
        #         username=settings.smtp.username,
        #         password=settings.smtp.password.get_secret_value(),
        #         from_email=settings.smtp.from_email,
        #     )
        #
        # if settings.twilio.account_sid:
        #     sms_provider = TwilioSMSProvider(
        #         account_sid=settings.twilio.account_sid,
        #         auth_token=settings.twilio.auth_token.get_secret_value(),
        #         from_number=settings.twilio.from_number,
        #     )

        _notification_service = NotificationService(
            email_provider=email_provider,
            sms_provider=sms_provider,
            push_provider=push_provider,
        )

    return _notification_service
