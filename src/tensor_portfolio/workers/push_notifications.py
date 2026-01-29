"""
Push Notification Worker Tasks.

Handles sending push notifications to mobile devices via Firebase Cloud Messaging (FCM).
"""

import json
import os
from datetime import datetime, timedelta

import structlog

from tensor_portfolio.config import get_settings
from tensor_portfolio.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)

# Firebase Admin SDK initialization
_firebase_initialized = False


def _init_firebase():
    """Initialize Firebase Admin SDK if not already initialized."""
    global _firebase_initialized

    if _firebase_initialized:
        return True

    settings = get_settings()

    if not settings.firebase.is_configured:
        logger.warning("firebase_not_configured", message="Firebase credentials not provided")
        return False

    try:
        import firebase_admin
        from firebase_admin import credentials

        if firebase_admin._apps:
            _firebase_initialized = True
            return True

        # Load credentials from path or JSON string
        if settings.firebase.credentials_path and os.path.exists(
            settings.firebase.credentials_path
        ):
            cred = credentials.Certificate(settings.firebase.credentials_path)
        elif settings.firebase.credentials_json:
            cred_dict = json.loads(settings.firebase.credentials_json.get_secret_value())
            cred = credentials.Certificate(cred_dict)
        else:
            logger.error("firebase_credentials_missing")
            return False

        firebase_admin.initialize_app(cred)
        _firebase_initialized = True
        logger.info("firebase_initialized_successfully")
        return True

    except Exception as e:
        logger.error("firebase_initialization_failed", error=str(e))
        return False


def _get_sync_db_session():
    """Get a synchronous database session for Celery workers."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    settings = get_settings()
    engine = create_engine(
        settings.database.url,  # Sync URL
        pool_size=5,
        max_overflow=10,
        pool_pre_ping=True,
    )
    Session = sessionmaker(bind=engine)
    return Session()


@celery_app.task(
    name="tensor_portfolio.workers.push_notifications.send_push_notification",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def send_push_notification(
    self,
    device_tokens: list[str],
    title: str,
    body: str,
    data: dict | None = None,
    notification_type: str = "general",
    priority: str = "normal",
):
    """
    Send push notification to multiple devices via Firebase Cloud Messaging.

    Args:
        device_tokens: List of FCM device tokens
        title: Notification title
        body: Notification body text
        data: Additional data payload
        notification_type: Type of notification (portfolio_rebalance, tax_loss_harvesting, etc.)
        priority: Notification priority (low, normal, high)

    Returns:
        Dict with success/failure counts

    Raises:
        Retry on transient failures
    """
    if not device_tokens:
        logger.warning("no_device_tokens_provided")
        return {"success": 0, "failure": 0, "error": "No device tokens provided"}

    settings = get_settings()

    # Check if Firebase is configured
    if not _init_firebase():
        if settings.firebase.fcm_dry_run or settings.is_development:
            # In dev/dry-run mode, simulate success
            logger.info(
                "push_notification_dry_run",
                title=title,
                body=body,
                notification_type=notification_type,
                token_count=len(device_tokens),
            )
            return {
                "success": len(device_tokens),
                "failure": 0,
                "total": len(device_tokens),
                "dry_run": True,
            }
        return {"success": 0, "failure": 0, "error": "Firebase not configured"}

    try:
        from firebase_admin import messaging

        # Prepare data payload (must be string values)
        data_payload = {"notification_type": notification_type}
        if data:
            data_payload.update({k: str(v) for k, v in data.items()})

        # Build the multicast message
        message = messaging.MulticastMessage(
            notification=messaging.Notification(
                title=title,
                body=body,
            ),
            data=data_payload,
            android=messaging.AndroidConfig(
                priority="high" if priority == "high" else "normal",
                notification=messaging.AndroidNotification(
                    channel_id="tensor_portfolio_default",
                    icon="ic_notification",
                    color="#1E88E5",
                ),
                ttl=timedelta(seconds=settings.firebase.default_ttl_seconds),
            ),
            apns=messaging.APNSConfig(
                headers={
                    "apns-priority": settings.firebase.ios_priority,
                },
                payload=messaging.APNSPayload(
                    aps=messaging.Aps(
                        badge=1,
                        sound="default",
                        content_available=True,
                    ),
                ),
            ),
            tokens=device_tokens,
        )

        # Send the notification (dry_run for testing)
        response = messaging.send_each_for_multicast(
            message,
            dry_run=settings.firebase.fcm_dry_run,
        )

        success_count = response.success_count
        failure_count = response.failure_count

        # Log failed tokens for debugging
        if failure_count > 0:
            for idx, send_response in enumerate(response.responses):
                if not send_response.success:
                    logger.warning(
                        "fcm_token_failed",
                        token_index=idx,
                        error=(
                            str(send_response.exception) if send_response.exception else "Unknown"
                        ),
                    )

        logger.info(
            "push_notification_sent",
            title=title,
            notification_type=notification_type,
            success_count=success_count,
            failure_count=failure_count,
            total_tokens=len(device_tokens),
        )

        return {
            "success": success_count,
            "failure": failure_count,
            "total": len(device_tokens),
        }

    except Exception as e:
        logger.error(
            "push_notification_failed",
            error=str(e),
            title=title,
            notification_type=notification_type,
        )
        raise self.retry(exc=e)


@celery_app.task(
    name="tensor_portfolio.workers.push_notifications.send_notification_to_user",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def send_notification_to_user(
    self,
    user_id: str,
    title: str,
    body: str,
    data: dict | None = None,
    notification_type: str = "general",
    priority: str = "normal",
):
    """
    Send push notification to all devices of a specific user.

    Fetches device tokens from database and sends notification.

    Args:
        user_id: User ID to send notification to
        title: Notification title
        body: Notification body text
        data: Additional data payload
        notification_type: Type of notification
        priority: Notification priority
    """
    try:
        from uuid import UUID

        from sqlalchemy import select

        from tensor_portfolio.data.models import DeviceToken

        # Fetch device tokens from database using sync session
        session = _get_sync_db_session()
        try:
            result = session.execute(
                select(DeviceToken.device_token)
                .where(DeviceToken.user_id == UUID(user_id))
                .where(DeviceToken.is_active)
            )
            tokens = [row[0] for row in result.fetchall()]
        finally:
            session.close()

        if not tokens:
            logger.info(
                "no_active_devices_for_user",
                user_id=user_id,
            )
            return {"success": 0, "failure": 0, "message": "No active devices"}

        # Delegate to send_push_notification
        return send_push_notification.delay(
            device_tokens=tokens,
            title=title,
            body=body,
            data=data,
            notification_type=notification_type,
            priority=priority,
        )

    except Exception as e:
        logger.error(
            "send_notification_to_user_failed",
            user_id=user_id,
            error=str(e),
        )
        raise self.retry(exc=e)


@celery_app.task(
    name="tensor_portfolio.workers.push_notifications.send_portfolio_rebalance_alert",
)
def send_portfolio_rebalance_alert(
    user_id: str,
    portfolio_id: str,
    portfolio_name: str,
    recommendation_summary: str,
):
    """
    Send push notification for portfolio rebalancing recommendation.
    """
    return send_notification_to_user.delay(
        user_id=user_id,
        title="Portfolio Rebalance Suggestion",
        body=f"{portfolio_name}: {recommendation_summary}",
        data={
            "portfolio_id": portfolio_id,
            "action": "view_optimization",
        },
        notification_type="portfolio_rebalance",
        priority="normal",
    )


@celery_app.task(
    name="tensor_portfolio.workers.push_notifications.send_tax_harvesting_alert",
)
def send_tax_harvesting_alert(
    user_id: str,
    portfolio_id: str,
    symbol: str,
    potential_savings: str,
):
    """
    Send push notification for tax-loss harvesting opportunity.
    """
    return send_notification_to_user.delay(
        user_id=user_id,
        title="Tax-Loss Harvesting Opportunity",
        body=f"Consider harvesting losses in {symbol}. Potential savings: {potential_savings}",
        data={
            "portfolio_id": portfolio_id,
            "symbol": symbol,
            "action": "view_tax_lots",
        },
        notification_type="tax_loss_harvesting",
        priority="normal",
    )


@celery_app.task(
    name="tensor_portfolio.workers.push_notifications.send_market_regime_alert",
)
def send_market_regime_alert(
    user_id: str,
    old_regime: str,
    new_regime: str,
):
    """
    Send push notification when market regime changes.
    """
    regime_labels = {
        "bull_low_vol": "Bull Market (Low Vol)",
        "bull_high_vol": "Bull Market (High Vol)",
        "bear_low_vol": "Bear Market (Low Vol)",
        "bear_high_vol": "Bear Market (High Vol)",
        "crisis": "Crisis Mode",
    }

    old_label = regime_labels.get(old_regime, old_regime)
    new_label = regime_labels.get(new_regime, new_regime)

    return send_notification_to_user.delay(
        user_id=user_id,
        title="Market Regime Change Detected",
        body=f"Market shifted from {old_label} to {new_label}. Consider reviewing your portfolio.",
        data={
            "old_regime": old_regime,
            "new_regime": new_regime,
            "action": "view_risk",
        },
        notification_type="market_regime",
        priority="high",
    )


@celery_app.task(
    name="tensor_portfolio.workers.push_notifications.send_price_alert",
)
def send_price_alert(
    user_id: str,
    symbol: str,
    alert_type: str,  # "above" or "below"
    target_price: str,
    current_price: str,
):
    """
    Send push notification for price alert trigger.
    """
    direction = "above" if alert_type == "above" else "below"

    return send_notification_to_user.delay(
        user_id=user_id,
        title=f"Price Alert: {symbol}",
        body=f"{symbol} is now {direction} ₹{target_price} (Current: ₹{current_price})",
        data={
            "symbol": symbol,
            "alert_type": alert_type,
            "target_price": target_price,
            "current_price": current_price,
            "action": "view_holding",
        },
        notification_type="price_alert",
        priority="high",
    )


@celery_app.task(
    name="tensor_portfolio.workers.push_notifications.send_risk_alert",
)
def send_risk_alert(
    user_id: str,
    portfolio_id: str,
    alert_type: str,  # "var_breach", "concentration", "drawdown"
    message: str,
):
    """
    Send push notification for risk-related alerts.
    """
    titles = {
        "var_breach": "Risk Alert: VaR Breach",
        "concentration": "Risk Alert: Concentration Warning",
        "drawdown": "Risk Alert: Drawdown Warning",
    }

    return send_notification_to_user.delay(
        user_id=user_id,
        title=titles.get(alert_type, "Risk Alert"),
        body=message,
        data={
            "portfolio_id": portfolio_id,
            "alert_type": alert_type,
            "action": "view_risk",
        },
        notification_type="risk_alert",
        priority="high",
    )


@celery_app.task(
    name="tensor_portfolio.workers.push_notifications.cleanup_inactive_tokens",
)
def cleanup_inactive_tokens():
    """
    Remove device tokens that have been inactive for more than 30 days.

    Runs as a scheduled task to keep the device token table clean.
    """
    try:
        from sqlalchemy import delete

        from tensor_portfolio.data.models import DeviceToken

        # Get sync database session
        session = _get_sync_db_session()
        try:
            cutoff = datetime.utcnow() - timedelta(days=30)
            result = session.execute(delete(DeviceToken).where(DeviceToken.updated_at < cutoff))
            session.commit()
            cleaned_count = result.rowcount

            logger.info(
                "inactive_tokens_cleaned",
                count=cleaned_count,
                cutoff_date=cutoff.isoformat(),
            )
            return {"cleaned": cleaned_count}

        finally:
            session.close()

    except Exception as e:
        logger.error("cleanup_inactive_tokens_failed", error=str(e))
        return {"cleaned": 0, "error": str(e)}
