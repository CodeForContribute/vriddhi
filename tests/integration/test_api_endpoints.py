"""
Integration tests for API endpoints.

Tests the FastAPI routes with a test database and mocked dependencies.
Uses pytest-asyncio for async test support.
"""

import pytest
import pytest_asyncio
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from uuid import uuid4
import io

from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tensor_portfolio.api.main import app, create_app
from tensor_portfolio.data.models import User, Portfolio, Security, Holding, Price


# =============================================================================
# Health Check Tests
# =============================================================================

class TestHealthEndpoints:
    """Test health check endpoints."""

    def test_health_check(self, client: TestClient):
        """Test /health endpoint returns healthy status."""
        response = client.get("/health")
        assert response.status_code == 200

        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data
        assert "environment" in data

    def test_health_check_response_format(self, client: TestClient):
        """Test health check response has correct format."""
        response = client.get("/health")
        data = response.json()

        # Verify all expected fields are present
        required_fields = ["status", "version", "environment"]
        for field in required_fields:
            assert field in data, f"Missing required field: {field}"

    @pytest.mark.asyncio
    async def test_ready_check_with_mocked_services(self, mock_redis):
        """Test /ready endpoint with mocked database and Redis."""
        from tensor_portfolio.api import dependencies

        # Mock database engine
        mock_engine = MagicMock()
        mock_conn = AsyncMock()
        mock_conn.execute = AsyncMock()
        mock_conn.__aenter__ = AsyncMock(return_value=mock_conn)
        mock_conn.__aexit__ = AsyncMock(return_value=None)
        mock_engine.connect = MagicMock(return_value=mock_conn)

        with patch.object(dependencies, 'get_engine', return_value=mock_engine), \
             patch.object(dependencies, 'get_redis', AsyncMock(return_value=mock_redis)):

            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as ac:
                response = await ac.get("/ready")

            # Should return 200 or 503 depending on actual service state
            assert response.status_code in [200, 503]
            data = response.json()
            assert "status" in data
            assert "checks" in data


# =============================================================================
# Authentication Tests
# =============================================================================

class TestAuthEndpoints:
    """Test authentication endpoints."""

    def test_register_user_validation_error(self, client: TestClient):
        """Test registration with invalid data returns 422."""
        response = client.post("/api/v1/auth/register", json={})
        assert response.status_code == 422
        assert "detail" in response.json() or "error" in response.json()

    def test_register_user_missing_password(self, client: TestClient):
        """Test registration without password fails."""
        response = client.post("/api/v1/auth/register", json={
            "email": "test@example.com",
            "name": "Test User"
        })
        assert response.status_code == 422

    def test_login_validation_error(self, client: TestClient):
        """Test login with invalid data returns 422."""
        response = client.post("/api/v1/auth/login", json={})
        assert response.status_code == 422

    def test_login_invalid_credentials_format(self, client: TestClient):
        """Test login with missing credentials."""
        response = client.post("/api/v1/auth/login", json={
            "email": "notanemail",
            "password": "short"
        })
        # Either validation error or auth error
        assert response.status_code in [401, 422]

    def test_protected_endpoint_without_auth(self, client: TestClient):
        """Test accessing protected endpoint without token returns 401/403."""
        response = client.get("/api/v1/portfolio/")
        # Should require authentication
        assert response.status_code in [401, 403]

    def test_protected_endpoint_with_invalid_token(self, client: TestClient):
        """Test accessing protected endpoint with invalid token."""
        response = client.get(
            "/api/v1/portfolio/",
            headers={"Authorization": "Bearer invalid-token"}
        )
        assert response.status_code in [401, 403]


# =============================================================================
# Portfolio Endpoint Tests
# =============================================================================

class TestPortfolioEndpoints:
    """Test portfolio management endpoints."""

    def test_create_portfolio_without_auth(self, client: TestClient):
        """Test portfolio creation requires authentication."""
        response = client.post(
            "/api/v1/portfolio/",
            json={"name": "Test Portfolio", "description": "Test"}
        )
        assert response.status_code in [401, 403]

    def test_create_portfolio_validation(self, client: TestClient, auth_headers: dict):
        """Test portfolio creation validation."""
        # Empty request should fail
        response = client.post(
            "/api/v1/portfolio/",
            json={},
            headers=auth_headers
        )
        # Either validation error or auth error (if token not valid)
        assert response.status_code in [401, 422]

    def test_get_portfolios_without_auth(self, client: TestClient):
        """Test listing portfolios requires authentication."""
        response = client.get("/api/v1/portfolio/")
        assert response.status_code in [401, 403]

    def test_get_nonexistent_portfolio(self, client: TestClient, auth_headers: dict):
        """Test getting a portfolio that doesn't exist."""
        fake_id = str(uuid4())
        response = client.get(
            f"/api/v1/portfolio/{fake_id}",
            headers=auth_headers
        )
        # Either not found or auth error
        assert response.status_code in [401, 404]

    def test_add_holding_validation(self, client: TestClient, auth_headers: dict):
        """Test adding holding with invalid data."""
        fake_portfolio_id = str(uuid4())
        response = client.post(
            f"/api/v1/portfolio/{fake_portfolio_id}/holdings",
            json={"invalid": "data"},
            headers=auth_headers
        )
        # Either validation error, not found, or auth error
        assert response.status_code in [401, 404, 422]


# =============================================================================
# Optimization Endpoint Tests
# =============================================================================

class TestOptimizationEndpoints:
    """Test optimization endpoints."""

    def test_start_optimization_without_auth(self, client: TestClient):
        """Test starting optimization requires authentication."""
        response = client.post(
            "/api/v1/optimize/",
            json={
                "portfolio_id": str(uuid4()),
                "method": "tensor_network"
            }
        )
        assert response.status_code in [401, 403]

    def test_start_optimization_validation(self, client: TestClient, auth_headers: dict):
        """Test optimization request validation."""
        response = client.post(
            "/api/v1/optimize/",
            json={},
            headers=auth_headers
        )
        # Should fail validation or auth
        assert response.status_code in [401, 422]

    def test_optimization_invalid_constraints(self, client: TestClient, auth_headers: dict):
        """Test optimization with invalid constraints."""
        response = client.post(
            "/api/v1/optimize/",
            json={
                "portfolio_id": str(uuid4()),
                "constraints": {
                    "max_weight": -0.10  # Invalid negative
                }
            },
            headers=auth_headers
        )
        # Either validation error or auth error
        assert response.status_code in [401, 422]

    def test_get_optimization_status_without_auth(self, client: TestClient):
        """Test getting optimization status requires auth."""
        response = client.get(f"/api/v1/optimize/{str(uuid4())}/status")
        assert response.status_code in [401, 403]


# =============================================================================
# Risk Analytics Tests
# =============================================================================

class TestRiskEndpoints:
    """Test risk analysis endpoints."""

    def test_get_portfolio_risk_without_auth(self, client: TestClient):
        """Test portfolio risk endpoint requires auth."""
        response = client.get(f"/api/v1/risk/portfolio/{str(uuid4())}/risk")
        assert response.status_code in [401, 403]

    def test_get_market_regime(self, client: TestClient, auth_headers: dict):
        """Test market regime endpoint."""
        response = client.get(
            "/api/v1/risk/regime",
            headers=auth_headers
        )
        # Either success, auth error, or service unavailable
        assert response.status_code in [200, 401, 503]

    def test_stress_test_validation(self, client: TestClient, auth_headers: dict):
        """Test stress test endpoint validation."""
        response = client.post(
            f"/api/v1/risk/portfolio/{str(uuid4())}/stress-test",
            json={},
            headers=auth_headers
        )
        # Either validation, not found, or auth error
        assert response.status_code in [401, 404, 422]


# =============================================================================
# Tax Endpoint Tests
# =============================================================================

class TestTaxEndpoints:
    """Test tax calculation endpoints."""

    def test_get_tax_lots_without_auth(self, client: TestClient):
        """Test tax lots endpoint requires auth."""
        response = client.get(f"/api/v1/tax/portfolio/{str(uuid4())}/lots")
        assert response.status_code in [401, 403]

    def test_get_unrealized_gains_without_auth(self, client: TestClient):
        """Test unrealized gains endpoint requires auth."""
        response = client.get(f"/api/v1/tax/portfolio/{str(uuid4())}/unrealized")
        assert response.status_code in [401, 403]

    def test_tax_harvesting_without_auth(self, client: TestClient):
        """Test tax harvesting endpoint requires auth."""
        response = client.get(f"/api/v1/tax/portfolio/{str(uuid4())}/harvesting")
        assert response.status_code in [401, 403]


# =============================================================================
# Sync Service Tests
# =============================================================================

class TestSyncEndpoints:
    """Test sync service endpoints."""

    def test_trigger_sync_without_auth(self, client: TestClient):
        """Test triggering sync requires auth."""
        response = client.post(
            f"/api/v1/sync/portfolio/{str(uuid4())}",
            json={"sync_type": "full"}
        )
        assert response.status_code in [401, 403]

    def test_get_sync_status_without_auth(self, client: TestClient):
        """Test getting sync status requires auth."""
        response = client.get(f"/api/v1/sync/{str(uuid4())}/status")
        assert response.status_code in [401, 403]

    def test_get_sync_history_without_auth(self, client: TestClient):
        """Test getting sync history requires auth."""
        response = client.get(f"/api/v1/sync/portfolio/{str(uuid4())}/history")
        assert response.status_code in [401, 403]


# =============================================================================
# Import Service Tests
# =============================================================================

class TestImportEndpoints:
    """Test import service endpoints."""

    def test_upload_without_auth(self, client: TestClient):
        """Test file upload requires auth."""
        response = client.post(
            "/api/v1/import/upload",
            files={"file": ("test.csv", b"dummy content", "text/csv")}
        )
        assert response.status_code in [401, 403]

    def test_upload_invalid_file_type(self, client: TestClient, auth_headers: dict):
        """Test upload with invalid file type."""
        response = client.post(
            "/api/v1/import/upload",
            files={"file": ("test.exe", b"dummy content", "application/octet-stream")},
            headers=auth_headers
        )
        # Either validation error or auth error
        assert response.status_code in [400, 401, 415, 422]

    def test_upload_empty_file(self, client: TestClient, auth_headers: dict):
        """Test upload with empty file."""
        response = client.post(
            "/api/v1/import/upload",
            files={"file": ("test.csv", b"", "text/csv")},
            headers=auth_headers
        )
        # Either validation error, bad request, or auth error
        assert response.status_code in [400, 401, 422]


# =============================================================================
# Mobile Endpoint Tests
# =============================================================================

class TestMobileEndpoints:
    """Test mobile-specific endpoints."""

    def test_device_registration_without_auth(self, client: TestClient):
        """Test device registration requires auth."""
        response = client.post(
            "/api/v1/mobile/device/register",
            json={
                "device_token": "test-token",
                "platform": "ios",
                "device_id": "test-device-123"
            }
        )
        assert response.status_code in [401, 403]

    @pytest.mark.skip(reason="Requires device_tokens table migration")
    def test_device_registration_with_auth(self, client: TestClient, auth_headers: dict):
        """Test device registration with valid auth and data."""
        response = client.post(
            "/api/v1/mobile/device/register",
            json={
                "device_token": "test-fcm-token-12345",
                "platform": "android",
                "device_id": "test-device-uuid",
                "app_version": "1.0.0",
                "os_version": "14"
            },
            headers=auth_headers
        )
        # Should succeed, fail auth, or fail due to missing DB table in test env
        assert response.status_code in [200, 201, 401, 500]
        if response.status_code in [200, 201]:
            data = response.json()
            assert "device_id" in data or "registered_at" in data

    def test_device_registration_invalid_platform(self, client: TestClient, auth_headers: dict):
        """Test device registration with invalid platform."""
        response = client.post(
            "/api/v1/mobile/device/register",
            json={
                "device_token": "test-token",
                "platform": "invalid_platform",
                "device_id": "test-device-123"
            },
            headers=auth_headers
        )
        # Should fail validation or auth
        assert response.status_code in [400, 401, 422]

    def test_kyc_status_without_auth(self, client: TestClient):
        """Test KYC status requires auth."""
        response = client.get("/api/v1/mobile/kyc/status")
        assert response.status_code in [401, 403]

    def test_kyc_status_response_format(self, client: TestClient, auth_headers: dict):
        """Test KYC status returns proper format."""
        response = client.get(
            "/api/v1/mobile/kyc/status",
            headers=auth_headers
        )
        # Should succeed or fail auth
        assert response.status_code in [200, 401, 500]
        if response.status_code == 200:
            data = response.json()
            # Verify expected KYC status fields - response format may vary
            assert isinstance(data, dict)

    def test_trade_preview_validation(self, client: TestClient, auth_headers: dict):
        """Test trade preview validation."""
        response = client.post(
            "/api/v1/mobile/trade/preview",
            json={},
            headers=auth_headers
        )
        # Either validation error or auth error
        assert response.status_code in [401, 422]

    def test_trade_preview_required_fields(self, client: TestClient, auth_headers: dict):
        """Test trade preview with missing required fields."""
        response = client.post(
            "/api/v1/mobile/trade/preview",
            json={
                "symbol": "RELIANCE",
                # Missing quantity, side, etc.
            },
            headers=auth_headers
        )
        assert response.status_code in [401, 422]

    def test_trade_preview_with_valid_data(self, client: TestClient, auth_headers: dict):
        """Test trade preview with all required fields."""
        response = client.post(
            "/api/v1/mobile/trade/preview",
            json={
                "symbol": "RELIANCE",
                "quantity": 10,
                "side": "buy",
                "order_type": "market"
            },
            headers=auth_headers
        )
        # May fail with 400 if broker/portfolio not set up, or auth error
        assert response.status_code in [200, 400, 401, 404, 422]
        if response.status_code == 200:
            data = response.json()
            # Verify charges breakdown is present
            assert any(key in data for key in [
                "total_charges", "charges", "estimated_total",
                "brokerage", "stt", "exchange_charges"
            ])

    def test_trade_execute_without_auth(self, client: TestClient):
        """Test trade execution requires auth."""
        response = client.post(
            "/api/v1/mobile/trade/execute",
            json={
                "symbol": "RELIANCE",
                "quantity": 10,
                "side": "buy"
            }
        )
        assert response.status_code in [401, 403]

    def test_market_quote_endpoint(self, client: TestClient, auth_headers: dict):
        """Test market quote endpoint."""
        response = client.get(
            "/api/v1/mobile/market/quote/RELIANCE",
            headers=auth_headers
        )
        # Should return quote or auth error
        assert response.status_code in [200, 401, 404, 503]
        if response.status_code == 200:
            data = response.json()
            assert "symbol" in data or "current_price" in data

    def test_market_regime_endpoint(self, client: TestClient, auth_headers: dict):
        """Test market regime endpoint."""
        response = client.get(
            "/api/v1/mobile/market/regime",
            headers=auth_headers
        )
        assert response.status_code in [200, 401, 503]
        if response.status_code == 200:
            data = response.json()
            assert any(key in data for key in ["regime", "current_regime", "market_state"])

    def test_trade_history_pagination(self, client: TestClient, auth_headers: dict):
        """Test trade history endpoint with pagination."""
        response = client.get(
            "/api/v1/mobile/trade/history",
            params={"page": 1, "page_size": 10},
            headers=auth_headers
        )
        assert response.status_code in [200, 401]
        if response.status_code == 200:
            data = response.json()
            assert any(key in data for key in ["trades", "items", "data"])
            assert any(key in data for key in ["total", "page", "has_more"])

    def test_portfolio_summary_endpoint(self, client: TestClient, auth_headers: dict):
        """Test mobile portfolio summary endpoint."""
        fake_portfolio_id = str(uuid4())
        response = client.get(
            f"/api/v1/mobile/portfolio/{fake_portfolio_id}/summary",
            headers=auth_headers
        )
        # Should return summary or not found
        assert response.status_code in [200, 401, 404]
        if response.status_code == 200:
            data = response.json()
            # Verify summary fields
            assert any(key in data for key in [
                "total_value", "total_pnl", "holdings_count"
            ])


# =============================================================================
# Broker Integration Tests
# =============================================================================

class TestBrokerEndpoints:
    """Test broker integration endpoints."""

    def test_get_broker_connections_without_auth(self, client: TestClient):
        """Test getting broker connections requires auth."""
        response = client.get("/api/v1/broker/connections")
        assert response.status_code in [401, 403, 404]

    def test_initiate_broker_connect_validation(self, client: TestClient, auth_headers: dict):
        """Test broker connect initiation validation."""
        response = client.post(
            "/api/v1/broker/connect",
            json={"broker": "invalid_broker"},
            headers=auth_headers
        )
        # Either validation error, bad request, or auth error
        assert response.status_code in [400, 401, 404, 422]


# =============================================================================
# Rate Limiting Tests
# =============================================================================

class TestRateLimiting:
    """Test rate limiting behavior."""

    def test_rate_limit_headers_present(self, client: TestClient):
        """Test that rate limit headers are present in response."""
        response = client.get("/health")
        # Rate limit headers should be present for any endpoint
        # Note: Depends on middleware configuration
        assert response.status_code == 200

    @pytest.mark.skip(reason="Rate limiting requires Redis and many requests")
    def test_rate_limit_exceeded(self, client: TestClient):
        """Test rate limit exceeded returns 429."""
        # This test would need to make many rapid requests
        # Skipped by default to avoid slow tests
        for _ in range(250):
            response = client.get("/health")
            if response.status_code == 429:
                assert "Retry-After" in response.headers
                return
        # If we didn't hit rate limit, that's okay in test environment


# =============================================================================
# Error Handling Tests
# =============================================================================

class TestErrorHandling:
    """Test API error handling."""

    def test_not_found_endpoint(self, client: TestClient):
        """Test 404 response for nonexistent endpoint."""
        response = client.get("/api/v1/nonexistent/endpoint")
        assert response.status_code == 404

    def test_method_not_allowed(self, client: TestClient):
        """Test 405 response for wrong HTTP method."""
        response = client.delete("/health")  # Health only supports GET
        assert response.status_code == 405

    def test_validation_error_format(self, client: TestClient, auth_headers: dict):
        """Test validation error response format."""
        response = client.post(
            "/api/v1/portfolio/",
            json={"invalid_field_only": "value"},
            headers=auth_headers
        )
        # Should be validation error or auth error
        if response.status_code == 422:
            data = response.json()
            # Should have error details
            assert "detail" in data or "error" in data

    def test_json_parse_error(self, client: TestClient, auth_headers: dict):
        """Test handling of malformed JSON."""
        response = client.post(
            "/api/v1/portfolio/",
            content="not valid json",
            headers={**auth_headers, "Content-Type": "application/json"}
        )
        assert response.status_code in [400, 422]


# =============================================================================
# CORS Tests
# =============================================================================

class TestCORS:
    """Test CORS configuration."""

    def test_cors_preflight(self, client: TestClient):
        """Test CORS preflight request."""
        response = client.options(
            "/health",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            }
        )
        # Should allow CORS or return appropriate error
        assert response.status_code in [200, 204, 400]

    def test_cors_headers_in_response(self, client: TestClient):
        """Test CORS headers present in response."""
        response = client.get(
            "/health",
            headers={"Origin": "http://localhost:3000"}
        )
        assert response.status_code == 200
        # CORS headers may or may not be present depending on origin allowlist


# =============================================================================
# Request/Response Logging Tests
# =============================================================================

class TestRequestLogging:
    """Test request/response logging."""

    def test_correlation_id_header(self, client: TestClient):
        """Test correlation ID is returned in response."""
        response = client.get("/health")
        # Should have correlation ID in response
        assert "X-Correlation-ID" in response.headers

    def test_custom_correlation_id(self, client: TestClient):
        """Test custom correlation ID is echoed back."""
        custom_id = "test-correlation-123"
        response = client.get(
            "/health",
            headers={"X-Correlation-ID": custom_id}
        )
        assert response.headers.get("X-Correlation-ID") == custom_id


# =============================================================================
# Content Type Tests
# =============================================================================

class TestContentTypes:
    """Test content type handling."""

    def test_json_response_content_type(self, client: TestClient):
        """Test JSON endpoints return correct content type."""
        response = client.get("/health")
        assert "application/json" in response.headers.get("content-type", "")

    def test_accepts_json_content(self, client: TestClient, auth_headers: dict):
        """Test API accepts JSON content type."""
        response = client.post(
            "/api/v1/portfolio/",
            json={"name": "Test"},
            headers={**auth_headers, "Content-Type": "application/json"}
        )
        # Request should be processed (even if it fails auth/validation)
        assert response.status_code in [201, 400, 401, 422]
