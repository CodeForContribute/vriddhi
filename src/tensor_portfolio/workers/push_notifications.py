"""
Push Notification Worker Tasks.

Handles sending push notifications to mobile devices via Firebase Cloud Messaging (FCM).
"""

from typing import Optional

import structlog

from tensor_portfolio.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)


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
    data: Optional[dict] = None,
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

    try:
        # TODO: Initialize Firebase Admin SDK
        # import firebase_admin
        # from firebase_admin import credentials, messaging
        #
        # if not firebase_admin._apps:
        #     cred = credentials.Certificate("path/to/serviceAccountKey.json")
        #     firebase_admin.initialize_app(cred)

        # Build the message
        # message = messaging.MulticastMessage(
        #     notification=messaging.Notification(
        #         title=title,
        #         body=body,
        #     ),
        #     data={
        #         "notification_type": notification_type,
        #         **(data or {}),
        #     },
        #     android=messaging.AndroidConfig(
        #         priority="high" if priority == "high" else "normal",
        #         notification=messaging.AndroidNotification(
        #             channel_id="tensor_portfolio_default",
        #             icon="ic_notification",
        #             color="#1E88E5",
        #         ),
        #     ),
        #     apns=messaging.APNSConfig(
        #         payload=messaging.APNSPayload(
        #             aps=messaging.Aps(
        #                 badge=1,
        #                 sound="default",
        #             ),
        #         ),
        #     ),
        #     tokens=device_tokens,
        # )

        # Send the notification
        # response = messaging.send_multicast(message)

        # Mock response for development
        success_count = len(device_tokens)
        failure_count = 0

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
    data: Optional[dict] = None,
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
        # TODO: Fetch device tokens from database
        # from tensor_portfolio.data.models import DeviceToken
        # from sqlalchemy import select
        #
        # async with get_db_session() as session:
        #     result = await session.execute(
        #         select(DeviceToken.device_token)
        #         .where(DeviceToken.user_id == user_id)
        #         .where(DeviceToken.is_active == True)
        #     )
        #     tokens = [row[0] for row in result.fetchall()]

        # Mock tokens for development
        tokens = []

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
    # TODO: Implement cleanup logic
    # from datetime import datetime, timedelta
    # from tensor_portfolio.data.models import DeviceToken
    # from sqlalchemy import delete
    #
    # async with get_db_session() as session:
    #     cutoff = datetime.utcnow() - timedelta(days=30)
    #     result = await session.execute(
    #         delete(DeviceToken).where(DeviceToken.updated_at < cutoff)
    #     )
    #     await session.commit()
    #     logger.info("inactive_tokens_cleaned", count=result.rowcount)

    logger.info("cleanup_inactive_tokens_completed")
    return {"cleaned": 0}
