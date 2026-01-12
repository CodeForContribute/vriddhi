"""
Tensor Portfolio - Audit Logging Middleware

Provides comprehensive audit logging for sensitive operations,
tracking user actions for compliance and security analysis.
"""

import json
import logging
import time
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, asdict

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from pydantic import BaseModel

from tensor_portfolio.config import settings

logger = logging.getLogger("audit")


class AuditAction(str, Enum):
    """Types of auditable actions."""
    # Authentication
    LOGIN = "auth.login"
    LOGOUT = "auth.logout"
    LOGIN_FAILED = "auth.login_failed"
    PASSWORD_CHANGE = "auth.password_change"
    TOKEN_REFRESH = "auth.token_refresh"
    MFA_ENABLED = "auth.mfa_enabled"
    MFA_DISABLED = "auth.mfa_disabled"

    # User management
    USER_CREATE = "user.create"
    USER_UPDATE = "user.update"
    USER_DELETE = "user.delete"
    PROFILE_UPDATE = "user.profile_update"

    # Portfolio operations
    PORTFOLIO_CREATE = "portfolio.create"
    PORTFOLIO_UPDATE = "portfolio.update"
    PORTFOLIO_DELETE = "portfolio.delete"
    HOLDINGS_IMPORT = "portfolio.holdings_import"

    # Trading operations
    ORDER_PLACE = "trade.order_place"
    ORDER_CANCEL = "trade.order_cancel"
    ORDER_MODIFY = "trade.order_modify"
    ORDER_EXECUTED = "trade.order_executed"

    # Broker operations
    BROKER_CONNECT = "broker.connect"
    BROKER_DISCONNECT = "broker.disconnect"
    BROKER_SYNC = "broker.sync"

    # Optimization operations
    OPTIMIZATION_RUN = "optimization.run"
    OPTIMIZATION_APPLY = "optimization.apply"

    # Admin operations
    SETTINGS_CHANGE = "admin.settings_change"
    API_KEY_CREATE = "admin.api_key_create"
    API_KEY_REVOKE = "admin.api_key_revoke"

    # Data access
    REPORT_GENERATE = "data.report_generate"
    EXPORT_DATA = "data.export"
    BULK_DATA_ACCESS = "data.bulk_access"


class AuditSeverity(str, Enum):
    """Severity level for audit events."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class AuditEvent:
    """Represents an audit log event."""
    event_id: str
    timestamp: str
    action: str
    severity: str
    user_id: Optional[str]
    user_email: Optional[str]
    ip_address: str
    user_agent: Optional[str]
    request_id: Optional[str]
    resource_type: Optional[str]
    resource_id: Optional[str]
    details: Dict[str, Any]
    status: str  # success, failure
    error_message: Optional[str]
    duration_ms: Optional[float]

    def to_json(self) -> str:
        """Convert to JSON string for logging."""
        return json.dumps(asdict(self), default=str)


class AuditLogger:
    """Centralized audit logging service."""

    # Map endpoints to audit actions
    ENDPOINT_ACTIONS: Dict[str, tuple[AuditAction, AuditSeverity]] = {
        # Authentication
        ("POST", "/api/auth/login"): (AuditAction.LOGIN, AuditSeverity.INFO),
        ("POST", "/api/auth/logout"): (AuditAction.LOGOUT, AuditSeverity.INFO),
        ("POST", "/api/auth/refresh"): (AuditAction.TOKEN_REFRESH, AuditSeverity.INFO),
        ("POST", "/api/auth/password"): (AuditAction.PASSWORD_CHANGE, AuditSeverity.WARNING),

        # User operations
        ("POST", "/api/users"): (AuditAction.USER_CREATE, AuditSeverity.WARNING),
        ("DELETE", "/api/users"): (AuditAction.USER_DELETE, AuditSeverity.CRITICAL),
        ("PUT", "/api/users/profile"): (AuditAction.PROFILE_UPDATE, AuditSeverity.INFO),

        # Portfolio operations
        ("POST", "/api/portfolios"): (AuditAction.PORTFOLIO_CREATE, AuditSeverity.INFO),
        ("DELETE", "/api/portfolios"): (AuditAction.PORTFOLIO_DELETE, AuditSeverity.WARNING),
        ("POST", "/api/portfolios/import"): (AuditAction.HOLDINGS_IMPORT, AuditSeverity.INFO),

        # Trading operations
        ("POST", "/api/orders"): (AuditAction.ORDER_PLACE, AuditSeverity.CRITICAL),
        ("DELETE", "/api/orders"): (AuditAction.ORDER_CANCEL, AuditSeverity.WARNING),

        # Broker operations
        ("POST", "/api/brokers/connect"): (AuditAction.BROKER_CONNECT, AuditSeverity.WARNING),
        ("DELETE", "/api/brokers"): (AuditAction.BROKER_DISCONNECT, AuditSeverity.WARNING),
        ("POST", "/api/brokers/sync"): (AuditAction.BROKER_SYNC, AuditSeverity.INFO),

        # Optimization
        ("POST", "/api/optimize"): (AuditAction.OPTIMIZATION_RUN, AuditSeverity.INFO),
        ("POST", "/api/optimize/apply"): (AuditAction.OPTIMIZATION_APPLY, AuditSeverity.CRITICAL),

        # Reports
        ("POST", "/api/reports"): (AuditAction.REPORT_GENERATE, AuditSeverity.INFO),
        ("GET", "/api/export"): (AuditAction.EXPORT_DATA, AuditSeverity.INFO),

        # Admin
        ("POST", "/api/admin/api-keys"): (AuditAction.API_KEY_CREATE, AuditSeverity.CRITICAL),
        ("DELETE", "/api/admin/api-keys"): (AuditAction.API_KEY_REVOKE, AuditSeverity.CRITICAL),
    }

    def __init__(self):
        self._setup_logger()

    def _setup_logger(self):
        """Configure the audit logger."""
        # Create a dedicated handler for audit logs
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))

        # Set up file handler for persistent audit logs
        try:
            file_handler = logging.FileHandler("/var/log/tensor-portfolio/audit.log")
            file_handler.setFormatter(logging.Formatter("%(message)s"))
            logger.addHandler(file_handler)
        except (PermissionError, FileNotFoundError):
            # Fall back to console only in development
            pass

        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False

    def should_audit(self, method: str, path: str) -> bool:
        """Check if an endpoint should be audited."""
        # Check exact match
        if (method, path) in self.ENDPOINT_ACTIONS:
            return True

        # Check prefix match for parameterized routes
        for (m, p), _ in self.ENDPOINT_ACTIONS.items():
            if m == method and path.startswith(p.rstrip("/")):
                return True

        return False

    def get_action_info(
        self, method: str, path: str
    ) -> tuple[AuditAction, AuditSeverity]:
        """Get audit action and severity for an endpoint."""
        # Check exact match first
        if (method, path) in self.ENDPOINT_ACTIONS:
            return self.ENDPOINT_ACTIONS[(method, path)]

        # Check prefix match
        for (m, p), info in self.ENDPOINT_ACTIONS.items():
            if m == method and path.startswith(p.rstrip("/")):
                return info

        return AuditAction.BULK_DATA_ACCESS, AuditSeverity.INFO

    def log_event(self, event: AuditEvent) -> None:
        """Log an audit event."""
        log_line = event.to_json()

        # Use appropriate log level based on severity
        if event.severity == AuditSeverity.CRITICAL.value:
            logger.warning(log_line)
        else:
            logger.info(log_line)

    def create_event(
        self,
        request: Request,
        response: Response,
        duration_ms: float,
        action: Optional[AuditAction] = None,
        severity: Optional[AuditSeverity] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None,
    ) -> AuditEvent:
        """Create an audit event from request/response."""
        # Get user info from request state
        user = getattr(request.state, "user", None)

        # Get action and severity if not provided
        if action is None or severity is None:
            detected_action, detected_severity = self.get_action_info(
                request.method, request.url.path
            )
            action = action or detected_action
            severity = severity or detected_severity

        return AuditEvent(
            event_id=str(uuid.uuid4()),
            timestamp=datetime.now(timezone.utc).isoformat(),
            action=action.value if isinstance(action, AuditAction) else action,
            severity=severity.value if isinstance(severity, AuditSeverity) else severity,
            user_id=str(user.id) if user else None,
            user_email=user.email if user else None,
            ip_address=self._get_client_ip(request),
            user_agent=request.headers.get("user-agent"),
            request_id=getattr(request.state, "request_id", None),
            resource_type=resource_type,
            resource_id=resource_id,
            details=details or {},
            status="success" if response.status_code < 400 else "failure",
            error_message=error_message,
            duration_ms=duration_ms,
        )

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP from request, handling proxies."""
        # Check X-Forwarded-For header (set by proxies/load balancers)
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            # Take the first IP (original client)
            return forwarded_for.split(",")[0].strip()

        # Check X-Real-IP header
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip

        # Fall back to direct connection IP
        if request.client:
            return request.client.host

        return "unknown"


# Global audit logger instance
audit_logger = AuditLogger()


class AuditMiddleware(BaseHTTPMiddleware):
    """Middleware for automatic audit logging of sensitive operations."""

    async def dispatch(self, request: Request, call_next) -> Response:
        # Skip non-auditable endpoints
        if not audit_logger.should_audit(request.method, request.url.path):
            return await call_next(request)

        start_time = time.time()
        error_message = None

        try:
            response = await call_next(request)
        except Exception as e:
            error_message = str(e)
            raise
        finally:
            duration_ms = (time.time() - start_time) * 1000

            # Create and log audit event
            if "response" in locals():
                event = audit_logger.create_event(
                    request=request,
                    response=response,
                    duration_ms=duration_ms,
                    error_message=error_message,
                )
                audit_logger.log_event(event)

        return response


# Decorator for manual audit logging
def audit_operation(
    action: AuditAction,
    severity: AuditSeverity = AuditSeverity.INFO,
    resource_type: Optional[str] = None,
):
    """Decorator to add audit logging to a function."""
    def decorator(func):
        async def wrapper(request: Request, *args, **kwargs):
            start_time = time.time()
            error_message = None
            resource_id = None

            try:
                result = await func(request, *args, **kwargs)

                # Try to extract resource ID from result
                if hasattr(result, "id"):
                    resource_id = str(result.id)

                return result
            except Exception as e:
                error_message = str(e)
                raise
            finally:
                duration_ms = (time.time() - start_time) * 1000

                # Create a mock response for the audit event
                class MockResponse:
                    status_code = 500 if error_message else 200

                event = audit_logger.create_event(
                    request=request,
                    response=MockResponse(),
                    duration_ms=duration_ms,
                    action=action,
                    severity=severity,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    error_message=error_message,
                )
                audit_logger.log_event(event)

        return wrapper
    return decorator


# Convenience function for manual audit logging
def log_audit(
    action: AuditAction,
    user_id: Optional[str],
    user_email: Optional[str],
    ip_address: str,
    severity: AuditSeverity = AuditSeverity.INFO,
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    status: str = "success",
    error_message: Optional[str] = None,
) -> None:
    """Manually log an audit event."""
    event = AuditEvent(
        event_id=str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc).isoformat(),
        action=action.value,
        severity=severity.value,
        user_id=user_id,
        user_email=user_email,
        ip_address=ip_address,
        user_agent=None,
        request_id=None,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details or {},
        status=status,
        error_message=error_message,
        duration_ms=None,
    )
    audit_logger.log_event(event)
