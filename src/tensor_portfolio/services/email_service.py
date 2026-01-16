"""
Email Service.

Handles sending emails via SendGrid, AWS SES, or SMTP.
"""

from typing import Optional

import structlog

from tensor_portfolio.config import get_settings

logger = structlog.get_logger(__name__)


class EmailService:
    """Service for sending emails."""

    def __init__(self):
        """Initialize email service."""
        self.settings = get_settings()
        self._sendgrid_client = None
        self._ses_client = None

    async def send_otp(
        self,
        email: str,
        otp: str,
        purpose: str = "verification",
    ) -> bool:
        """
        Send OTP email.

        Args:
            email: Recipient email address
            otp: The OTP code
            purpose: Purpose of OTP (verification, login, etc.)

        Returns:
            True if sent successfully, False otherwise
        """
        subject = "Your Tensor Portfolio Verification Code"
        body = f"""
Hello,

Your verification code for Tensor Portfolio is: {otp}

This code will expire in 5 minutes.

If you didn't request this code, please ignore this email.

Best regards,
Tensor Portfolio Team
        """.strip()

        return await self.send_email(email, subject, body)

    async def send_email(
        self,
        to: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
    ) -> bool:
        """
        Send an email.

        Args:
            to: Recipient email address
            subject: Email subject
            body: Plain text body
            html_body: Optional HTML body

        Returns:
            True if sent successfully, False otherwise
        """
        settings = self.settings

        # Check if email sending is configured
        if not settings.email.is_configured:
            logger.warning(
                "email_not_configured",
                message="Email service not configured. Logging email instead.",
                to=to,
                subject=subject,
            )
            # In development, just log the email
            logger.info(
                "email_logged",
                to=to,
                subject=subject,
                body=body[:100] + "..." if len(body) > 100 else body,
            )
            return True

        try:
            provider = settings.email.provider

            if provider == "sendgrid":
                return await self._send_via_sendgrid(to, subject, body, html_body)
            elif provider == "ses":
                return await self._send_via_ses(to, subject, body, html_body)
            elif provider == "smtp":
                return await self._send_via_smtp(to, subject, body, html_body)
            else:
                logger.error("unknown_email_provider", provider=provider)
                return False

        except Exception as e:
            logger.error("email_send_failed", error=str(e), to=to, subject=subject)
            return False

    async def _send_via_sendgrid(
        self,
        to: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
    ) -> bool:
        """Send email via SendGrid."""
        try:
            from sendgrid import SendGridAPIClient
            from sendgrid.helpers.mail import Mail, Content

            settings = self.settings

            if self._sendgrid_client is None:
                self._sendgrid_client = SendGridAPIClient(
                    settings.email.sendgrid_api_key.get_secret_value()
                )

            message = Mail(
                from_email=settings.email.from_email,
                to_emails=to,
                subject=subject,
            )

            if html_body:
                message.add_content(Content("text/html", html_body))
            else:
                message.add_content(Content("text/plain", body))

            response = self._sendgrid_client.send(message)

            if response.status_code in (200, 201, 202):
                logger.info(
                    "email_sent_sendgrid",
                    to=to,
                    subject=subject,
                    status_code=response.status_code,
                )
                return True
            else:
                logger.error(
                    "sendgrid_error",
                    status_code=response.status_code,
                    body=response.body,
                )
                return False

        except ImportError:
            logger.error("sendgrid_not_installed", message="pip install sendgrid")
            return False
        except Exception as e:
            logger.error("sendgrid_exception", error=str(e))
            return False

    async def _send_via_ses(
        self,
        to: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
    ) -> bool:
        """Send email via AWS SES."""
        try:
            import boto3

            settings = self.settings

            if self._ses_client is None:
                self._ses_client = boto3.client(
                    "ses",
                    region_name=settings.email.ses_region,
                    aws_access_key_id=settings.email.ses_access_key_id,
                    aws_secret_access_key=settings.email.ses_secret_access_key.get_secret_value(),
                )

            body_content = {"Text": {"Data": body, "Charset": "UTF-8"}}
            if html_body:
                body_content["Html"] = {"Data": html_body, "Charset": "UTF-8"}

            response = self._ses_client.send_email(
                Source=settings.email.from_email,
                Destination={"ToAddresses": [to]},
                Message={
                    "Subject": {"Data": subject, "Charset": "UTF-8"},
                    "Body": body_content,
                },
            )

            logger.info(
                "email_sent_ses",
                to=to,
                subject=subject,
                message_id=response.get("MessageId"),
            )
            return True

        except ImportError:
            logger.error("boto3_not_installed", message="pip install boto3")
            return False
        except Exception as e:
            logger.error("ses_exception", error=str(e))
            return False

    async def _send_via_smtp(
        self,
        to: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
    ) -> bool:
        """Send email via SMTP."""
        try:
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart

            settings = self.settings

            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = settings.email.from_email
            msg["To"] = to

            msg.attach(MIMEText(body, "plain"))
            if html_body:
                msg.attach(MIMEText(html_body, "html"))

            with smtplib.SMTP(
                settings.email.smtp_host,
                settings.email.smtp_port,
            ) as server:
                if settings.email.smtp_use_tls:
                    server.starttls()
                if settings.email.smtp_username and settings.email.smtp_password:
                    server.login(
                        settings.email.smtp_username,
                        settings.email.smtp_password.get_secret_value(),
                    )
                server.sendmail(
                    settings.email.from_email,
                    to,
                    msg.as_string(),
                )

            logger.info("email_sent_smtp", to=to, subject=subject)
            return True

        except Exception as e:
            logger.error("smtp_exception", error=str(e))
            return False


# Singleton instance
_email_service: Optional[EmailService] = None


def get_email_service() -> EmailService:
    """Get or create email service instance."""
    global _email_service
    if _email_service is None:
        _email_service = EmailService()
    return _email_service
