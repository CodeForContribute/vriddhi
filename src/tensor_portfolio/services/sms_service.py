"""
SMS Service.

Handles sending SMS via MSG91 (India-focused) or Twilio.
"""

from typing import Optional
import urllib.parse

import structlog

from tensor_portfolio.config import get_settings

logger = structlog.get_logger(__name__)


class SMSService:
    """Service for sending SMS messages."""

    def __init__(self):
        """Initialize SMS service."""
        self.settings = get_settings()

    async def send_otp(
        self,
        phone: str,
        otp: str,
        purpose: str = "verification",
    ) -> bool:
        """
        Send OTP via SMS.

        Args:
            phone: Phone number (with country code for international)
            otp: The OTP code
            purpose: Purpose of OTP (verification, login, etc.)

        Returns:
            True if sent successfully, False otherwise
        """
        # Format message
        message = f"Your Tensor Portfolio verification code is {otp}. Valid for 5 minutes. Do not share this code."

        return await self.send_sms(phone, message)

    async def send_sms(
        self,
        phone: str,
        message: str,
    ) -> bool:
        """
        Send an SMS.

        Args:
            phone: Phone number
            message: Message content

        Returns:
            True if sent successfully, False otherwise
        """
        settings = self.settings

        # Check if SMS sending is configured
        if not settings.sms.is_configured:
            logger.warning(
                "sms_not_configured",
                message="SMS service not configured. Logging SMS instead.",
                phone=phone[-4:],
            )
            # In development, just log the SMS
            logger.info(
                "sms_logged",
                phone=f"****{phone[-4:]}",
                message=message,
            )
            return True

        try:
            provider = settings.sms.provider

            if provider == "msg91":
                return await self._send_via_msg91(phone, message)
            elif provider == "twilio":
                return await self._send_via_twilio(phone, message)
            else:
                logger.error("unknown_sms_provider", provider=provider)
                return False

        except Exception as e:
            logger.error("sms_send_failed", error=str(e), phone=f"****{phone[-4:]}")
            return False

    async def _send_via_msg91(
        self,
        phone: str,
        message: str,
    ) -> bool:
        """Send SMS via MSG91."""
        try:
            import aiohttp

            settings = self.settings

            # MSG91 API endpoint for transactional SMS
            url = "https://api.msg91.com/api/v5/flow/"

            # Ensure phone has country code
            if not phone.startswith("+"):
                phone = f"+91{phone}"  # Default to India

            # MSG91 uses template-based SMS (Flow API)
            # For OTP, they have a dedicated OTP API
            # Using the Flow API for transactional messages
            headers = {
                "authkey": settings.sms.msg91_auth_key.get_secret_value(),
                "Content-Type": "application/json",
            }

            payload = {
                "template_id": settings.sms.msg91_template_id,
                "recipients": [
                    {
                        "mobiles": phone.replace("+", ""),
                        "message": message,
                    }
                ],
            }

            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload, headers=headers) as response:
                    if response.status == 200:
                        result = await response.json()
                        logger.info(
                            "sms_sent_msg91",
                            phone=f"****{phone[-4:]}",
                            request_id=result.get("request_id"),
                        )
                        return True
                    else:
                        error_text = await response.text()
                        logger.error(
                            "msg91_error",
                            status_code=response.status,
                            error=error_text,
                        )
                        return False

        except ImportError:
            logger.error("aiohttp_not_installed", message="pip install aiohttp")
            return False
        except Exception as e:
            logger.error("msg91_exception", error=str(e))
            return False

    async def _send_via_twilio(
        self,
        phone: str,
        message: str,
    ) -> bool:
        """Send SMS via Twilio."""
        try:
            from twilio.rest import Client

            settings = self.settings

            client = Client(
                settings.sms.twilio_account_sid,
                settings.sms.twilio_auth_token.get_secret_value(),
            )

            # Ensure phone has country code
            if not phone.startswith("+"):
                phone = f"+91{phone}"  # Default to India

            message_response = client.messages.create(
                body=message,
                from_=settings.sms.twilio_phone_number,
                to=phone,
            )

            logger.info(
                "sms_sent_twilio",
                phone=f"****{phone[-4:]}",
                sid=message_response.sid,
            )
            return True

        except ImportError:
            logger.error("twilio_not_installed", message="pip install twilio")
            return False
        except Exception as e:
            logger.error("twilio_exception", error=str(e))
            return False


# Singleton instance
_sms_service: Optional[SMSService] = None


def get_sms_service() -> SMSService:
    """Get or create SMS service instance."""
    global _sms_service
    if _sms_service is None:
        _sms_service = SMSService()
    return _sms_service
