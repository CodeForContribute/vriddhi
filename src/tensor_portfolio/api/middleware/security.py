"""
Security middleware for production-ready security headers.

Implements OWASP security best practices including:
- Strict Transport Security (HSTS)
- Content Security Policy
- X-Frame-Options
- X-Content-Type-Options
- Referrer-Policy
- Permissions-Policy
"""

from collections.abc import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from tensor_portfolio.config import get_settings


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Middleware to add security headers to all responses.

    In production, Nginx will handle most of these headers,
    but this provides a defense-in-depth approach.
    """

    def __init__(
        self,
        app,
        enable_hsts: bool = True,
        hsts_max_age: int = 63072000,  # 2 years
        hsts_include_subdomains: bool = True,
        hsts_preload: bool = False,
        enable_csp: bool = True,
        csp_policy: str | None = None,
    ):
        super().__init__(app)
        self.enable_hsts = enable_hsts
        self.hsts_max_age = hsts_max_age
        self.hsts_include_subdomains = hsts_include_subdomains
        self.hsts_preload = hsts_preload
        self.enable_csp = enable_csp
        self.csp_policy = csp_policy or self._default_csp_policy()

    def _default_csp_policy(self) -> str:
        """Default Content Security Policy for the application."""
        settings = get_settings()

        # Allow API origins for connect-src
        allowed_origins = " ".join(settings.security.allowed_origins)

        return "; ".join(
            [
                "default-src 'self'",
                "script-src 'self' 'unsafe-inline' 'unsafe-eval'",  # Required for some charting libraries
                "style-src 'self' 'unsafe-inline'",
                "img-src 'self' data: https:",
                "font-src 'self' data:",
                f"connect-src 'self' {allowed_origins} wss:",
                "frame-ancestors 'self'",
                "form-action 'self'",
                "base-uri 'self'",
                "object-src 'none'",
            ]
        )

    def _build_hsts_header(self) -> str:
        """Build the HSTS header value."""
        parts = [f"max-age={self.hsts_max_age}"]
        if self.hsts_include_subdomains:
            parts.append("includeSubDomains")
        if self.hsts_preload:
            parts.append("preload")
        return "; ".join(parts)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Add security headers to the response."""
        response = await call_next(request)

        settings = get_settings()

        # Only add HSTS in production (requires HTTPS)
        if self.enable_hsts and settings.is_production:
            response.headers["Strict-Transport-Security"] = self._build_hsts_header()

        # X-Frame-Options - prevent clickjacking
        response.headers["X-Frame-Options"] = "SAMEORIGIN"

        # X-Content-Type-Options - prevent MIME sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"

        # X-XSS-Protection - legacy but still useful
        response.headers["X-XSS-Protection"] = "1; mode=block"

        # Referrer-Policy - control referrer information
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # Content-Security-Policy
        if self.enable_csp:
            response.headers["Content-Security-Policy"] = self.csp_policy

        # Permissions-Policy - restrict browser features
        response.headers["Permissions-Policy"] = (
            "accelerometer=(), "
            "camera=(), "
            "geolocation=(), "
            "gyroscope=(), "
            "magnetometer=(), "
            "microphone=(), "
            "payment=(), "
            "usb=()"
        )

        # Cache-Control for API responses
        if request.url.path.startswith("/api/"):
            # Don't cache API responses by default
            if "Cache-Control" not in response.headers:
                response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
                response.headers["Pragma"] = "no-cache"

        return response


class SecureCookieMiddleware(BaseHTTPMiddleware):
    """
    Middleware to ensure cookies have secure attributes.

    Adds Secure, HttpOnly, and SameSite attributes to cookies.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)

        settings = get_settings()

        # Modify Set-Cookie headers to add security attributes
        if "set-cookie" in response.headers:
            cookies = response.headers.getlist("set-cookie")
            response.headers.pop("set-cookie")

            for cookie in cookies:
                # Add security attributes if not present
                if "Secure" not in cookie and settings.is_production:
                    cookie += "; Secure"
                if "HttpOnly" not in cookie:
                    cookie += "; HttpOnly"
                if "SameSite" not in cookie:
                    cookie += "; SameSite=Lax"

                response.headers.append("set-cookie", cookie)

        return response
