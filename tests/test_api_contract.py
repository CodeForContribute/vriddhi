"""
API Contract Tests.

Verifies that all frontend API endpoints exist in the backend.
This catches route mismatches between frontend and backend early.

Run with: pytest tests/test_api_contract.py -v
"""

import pytest
from fastapi.testclient import TestClient

# Import the FastAPI app
from vriddhi.api.main import app

# All API endpoints that the frontend expects
# Format: (HTTP_METHOD, PATH_PATTERN, DESCRIPTION)
FRONTEND_EXPECTED_ROUTES = [
    # Auth routes
    ("POST", "/api/v1/auth/login", "User login"),
    ("POST", "/api/v1/auth/register", "User registration"),
    ("POST", "/api/v1/auth/refresh", "Token refresh"),
    ("GET", "/api/v1/auth/me", "Get current user"),
    ("GET", "/api/v1/auth/profile", "Get user profile"),
    ("PUT", "/api/v1/auth/profile", "Update user profile"),
    ("POST", "/api/v1/auth/change-password", "Change password"),
    ("GET", "/api/v1/auth/sessions", "List active sessions"),
    ("DELETE", "/api/v1/auth/sessions/{session_id}", "Revoke session"),
    ("DELETE", "/api/v1/auth/account", "Delete account"),
    # Portfolio routes
    ("GET", "/api/v1/portfolio/", "List portfolios"),
    ("POST", "/api/v1/portfolio/", "Create portfolio"),
    ("GET", "/api/v1/portfolio/{portfolio_id}", "Get portfolio"),
    ("PUT", "/api/v1/portfolio/{portfolio_id}", "Update portfolio"),
    ("DELETE", "/api/v1/portfolio/{portfolio_id}", "Delete portfolio"),
    ("GET", "/api/v1/portfolio/{portfolio_id}/holdings", "Get holdings"),
    ("POST", "/api/v1/portfolio/{portfolio_id}/holdings", "Import holdings"),
    ("POST", "/api/v1/portfolio/{portfolio_id}/holdings/add", "Add holding"),
    ("POST", "/api/v1/portfolio/{portfolio_id}/holdings/csv", "Import holdings CSV"),
    ("GET", "/api/v1/portfolio/{portfolio_id}/summary", "Get portfolio summary"),
    ("GET", "/api/v1/portfolio/{portfolio_id}/performance", "Get portfolio performance"),
    ("GET", "/api/v1/portfolio/{portfolio_id}/history", "Get portfolio history"),
    ("GET", "/api/v1/portfolio/{portfolio_id}/tax-lots", "Get portfolio tax lots"),
    ("GET", "/api/v1/portfolio/securities/search", "Search securities"),
    ("GET", "/api/v1/portfolio/securities/{symbol}", "Get security"),
    ("POST", "/api/v1/portfolio/calculate-charges", "Calculate transaction charges"),
    ("GET", "/api/v1/portfolio/export", "Export all user data"),
    # Tax routes (Frontend-compatible)
    ("GET", "/api/v1/tax/lots/{portfolio_id}", "Get tax lots (simple)"),
    ("GET", "/api/v1/tax/unrealized-gains/{portfolio_id}", "Get unrealized gains"),
    ("GET", "/api/v1/tax/harvesting/{portfolio_id}", "Get harvesting opportunities"),
    ("GET", "/api/v1/tax/near-ltcg/{portfolio_id}", "Get near LTCG positions"),
    ("GET", "/api/v1/tax/rates", "Get tax rates"),
    # Tax routes (Full API)
    ("GET", "/api/v1/tax/portfolio/{portfolio_id}/lots", "Get tax lots (detailed)"),
    ("GET", "/api/v1/tax/portfolio/{portfolio_id}/unrealized", "Get unrealized summary"),
    ("GET", "/api/v1/tax/portfolio/{portfolio_id}/harvest", "Get harvest opportunities"),
    ("POST", "/api/v1/tax/portfolio/{portfolio_id}/harvest/{lot_id}", "Execute harvest"),
    ("POST", "/api/v1/tax/portfolio/{portfolio_id}/harvest-all", "Execute harvest all"),
    ("GET", "/api/v1/tax/portfolio/{portfolio_id}/liability", "Get tax liability"),
    ("GET", "/api/v1/tax/portfolio/{portfolio_id}/realized", "Get realized gains"),
    ("GET", "/api/v1/tax/portfolio/{portfolio_id}/schedule-cg", "Download Schedule CG"),
    ("GET", "/api/v1/tax/portfolio/{portfolio_id}/ltcg-transitions", "Get LTCG transitions"),
    # Risk routes
    ("GET", "/api/v1/risk/metrics/{portfolio_id}", "Get risk metrics"),
    ("GET", "/api/v1/risk/factors/{portfolio_id}", "Get factor exposures"),
    ("GET", "/api/v1/risk/regime", "Get current market regime"),
    ("GET", "/api/v1/risk/regime/history", "Get regime history"),
    ("GET", "/api/v1/risk/correlation/{portfolio_id}", "Get correlation matrix"),
    ("GET", "/api/v1/risk/portfolio/{portfolio_id}/risk", "Get portfolio risk (detailed)"),
    ("GET", "/api/v1/risk/portfolio/{portfolio_id}/factors", "Get factor exposures (detailed)"),
    ("GET", "/api/v1/risk/portfolio/{portfolio_id}/stress", "Get stress test results"),
    ("GET", "/api/v1/risk/vix", "Get India VIX data"),
    ("GET", "/api/v1/risk/fii-dii", "Get FII/DII flows"),
    # Optimization routes
    ("POST", "/api/v1/optimize/", "Start optimization"),
    ("GET", "/api/v1/optimize/{job_id}/status", "Get optimization status"),
    ("GET", "/api/v1/optimize/{job_id}/result", "Get optimization result"),
    # Sync routes
    ("POST", "/api/v1/sync/quick/{portfolio_id}", "Quick sync"),
    ("POST", "/api/v1/sync/full/{portfolio_id}", "Full sync"),
    ("GET", "/api/v1/sync/status/{portfolio_id}", "Get sync status"),
    ("GET", "/api/v1/sync/result/{sync_id}", "Get sync result"),
    ("GET", "/api/v1/sync/progress/{portfolio_id}", "Get sync progress"),
    ("GET", "/api/v1/sync/history/{portfolio_id}", "Get sync history"),
    # Broker routes
    ("GET", "/api/v1/brokers/", "List broker connections"),
    ("POST", "/api/v1/brokers/connect", "Connect broker"),
    ("POST", "/api/v1/brokers/callback", "Broker OAuth callback"),
    ("DELETE", "/api/v1/brokers/{broker}", "Disconnect broker"),
    ("POST", "/api/v1/brokers/{broker}/sync/{portfolio_id}", "Sync holdings from broker"),
    ("GET", "/api/v1/brokers/{broker}/holdings", "Get broker holdings"),
    # Import routes
    ("GET", "/api/v1/import/formats", "Get supported formats"),
    ("POST", "/api/v1/import/{portfolio_id}/preview", "Preview import"),
    ("POST", "/api/v1/import/{portfolio_id}/confirm", "Confirm import"),
    ("POST", "/api/v1/import/{portfolio_id}/quick-import", "Quick import"),
    ("GET", "/api/v1/import/template", "Get import template"),
    # Notification routes
    ("GET", "/api/v1/notifications/", "List notifications"),
    ("GET", "/api/v1/notifications/unread-count", "Get unread count"),
    ("GET", "/api/v1/notifications/preferences", "Get notification preferences"),
    ("PUT", "/api/v1/notifications/preferences", "Update notification preferences"),
    ("GET", "/api/v1/notifications/{notification_id}", "Get notification"),
    ("PUT", "/api/v1/notifications/{notification_id}/read", "Mark notification read"),
    ("PUT", "/api/v1/notifications/{notification_id}/unread", "Mark notification unread"),
    ("PUT", "/api/v1/notifications/read-all", "Mark all notifications read"),
    ("DELETE", "/api/v1/notifications/{notification_id}", "Delete notification"),
    ("GET", "/api/v1/notifications/types/list", "List notification types"),
    ("POST", "/api/v1/notifications/test", "Send test notification"),
    ("GET", "/api/v1/notifications/history", "Get notification history"),
    ("GET", "/api/v1/notifications/health", "Get notification service health"),
    ("GET", "/api/v1/notifications/channels", "List notification channels"),
    ("GET", "/api/v1/notifications/categories", "List notification categories"),
    # Report routes
    ("POST", "/api/v1/reports/portfolio/{portfolio_id}/generate", "Generate portfolio report"),
    (
        "GET",
        "/api/v1/reports/portfolio/{portfolio_id}/download/{report_type}",
        "Download portfolio report",
    ),
    ("POST", "/api/v1/reports/schedule", "Schedule recurring report"),
    ("GET", "/api/v1/reports/types", "List report types"),
    # Market routes
    ("GET", "/api/v1/markets/status", "Get market status"),
    ("GET", "/api/v1/markets/indices", "Get market indices"),
    ("GET", "/api/v1/markets/top-movers", "Get top movers"),
    ("GET", "/api/v1/markets/fii-dii", "Get FII/DII data"),
    ("GET", "/api/v1/markets/stocks", "List stocks"),
    ("GET", "/api/v1/markets/stocks/search", "Search stocks"),
    ("GET", "/api/v1/markets/stocks/{symbol}", "Get stock details"),
    ("GET", "/api/v1/markets/stocks/{symbol}/quote", "Get stock quote"),
    ("GET", "/api/v1/markets/stocks/{symbol}/historical", "Get stock historical data"),
    ("GET", "/api/v1/markets/mutual-funds", "List mutual funds"),
    ("GET", "/api/v1/markets/mutual-funds/search", "Search mutual funds"),
    ("GET", "/api/v1/markets/mutual-funds/{scheme_code}", "Get mutual fund details"),
    ("GET", "/api/v1/markets/mutual-funds/{scheme_code}/historical", "Get MF historical data"),
    ("GET", "/api/v1/markets/watchlists", "List watchlists"),
    ("POST", "/api/v1/markets/watchlists", "Create watchlist"),
    ("GET", "/api/v1/markets/watchlists/{watchlist_id}", "Get watchlist"),
    ("PUT", "/api/v1/markets/watchlists/{watchlist_id}", "Update watchlist"),
    ("DELETE", "/api/v1/markets/watchlists/{watchlist_id}", "Delete watchlist"),
    ("POST", "/api/v1/markets/watchlists/{watchlist_id}/items", "Add watchlist item"),
    (
        "DELETE",
        "/api/v1/markets/watchlists/{watchlist_id}/items/{item_id}",
        "Remove watchlist item",
    ),
    # Health check (at root level, not under /api/v1)
    ("GET", "/health", "Health check"),
    ("GET", "/ready", "Readiness check"),
]


def normalize_path(path: str) -> str:
    """
    Normalize path for comparison.
    Converts path parameters to a standard format.
    """
    import re

    # Convert {param} to {param_name} format (OpenAPI style)
    # and handle various naming conventions
    normalized = re.sub(r"\{[^}]+\}", "{param}", path)
    return normalized


def get_backend_routes(client: TestClient) -> set[tuple[str, str]]:
    """
    Get all routes from the backend OpenAPI spec.

    Returns a set of (method, normalized_path) tuples.
    """
    response = client.get("/openapi.json")
    assert response.status_code == 200, "Failed to fetch OpenAPI spec"

    openapi = response.json()
    routes = set()

    for path, methods in openapi.get("paths", {}).items():
        for method in methods:
            if method.upper() in ("GET", "POST", "PUT", "DELETE", "PATCH"):
                routes.add((method.upper(), normalize_path(path)))

    return routes


class TestAPIContract:
    """Test suite for API contract verification."""

    @pytest.fixture(scope="class")
    def client(self):
        """Create test client."""
        return TestClient(app)

    @pytest.fixture(scope="class")
    def backend_routes(self, client):
        """Get all backend routes."""
        return get_backend_routes(client)

    def test_openapi_spec_accessible(self, client):
        """Verify OpenAPI spec is accessible."""
        response = client.get("/openapi.json")
        assert response.status_code == 200
        assert "paths" in response.json()

    def test_all_frontend_routes_exist(self, client, backend_routes):
        """
        Verify all frontend expected routes exist in backend.

        This is the main contract test that catches route mismatches.
        """
        missing_routes = []

        for method, path, description in FRONTEND_EXPECTED_ROUTES:
            normalized_path = normalize_path(path)
            if (method, normalized_path) not in backend_routes:
                missing_routes.append(f"{method} {path} ({description})")

        if missing_routes:
            pytest.fail(
                "Frontend expects these routes but backend doesn't have them:\n"
                + "\n".join(f"  - {r}" for r in missing_routes)
            )

    @pytest.mark.parametrize(
        "method,path,description",
        FRONTEND_EXPECTED_ROUTES,
        ids=[f"{m} {p}" for m, p, _ in FRONTEND_EXPECTED_ROUTES],
    )
    def test_individual_route_exists(self, method, path, description, backend_routes):
        """Test each frontend route individually for better error reporting."""
        normalized_path = normalize_path(path)
        assert (
            method,
            normalized_path,
        ) in backend_routes, f"Route not found: {method} {path} ({description})"


class TestRouteResponseFormats:
    """Test that routes return expected response formats."""

    @pytest.fixture(scope="class")
    def client(self):
        """Create test client."""
        return TestClient(app)

    def test_health_endpoint(self, client):
        """Test health endpoint returns expected format."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data

    def test_tax_rates_endpoint(self, client):
        """Test tax rates endpoint returns expected format."""
        response = client.get("/api/v1/tax/rates")
        # Should return 401 Unauthorized (needs auth) but route exists
        assert response.status_code in [200, 401, 403]

    def test_market_status_endpoint(self, client):
        """Test market status endpoint returns expected format."""
        response = client.get("/api/v1/markets/status")
        # Should return 401 Unauthorized (needs auth) but route exists
        assert response.status_code in [200, 401, 403]


class TestAuthRequirements:
    """Test that protected routes require authentication."""

    @pytest.fixture(scope="class")
    def client(self):
        """Create test client."""
        return TestClient(app)

    @pytest.mark.parametrize(
        "method,path",
        [
            ("GET", "/api/v1/portfolio/"),
            ("GET", "/api/v1/tax/lots/test-id"),
            ("GET", "/api/v1/risk/metrics/test-id"),
            ("GET", "/api/v1/notifications/"),
        ],
    )
    def test_protected_routes_require_auth(self, client, method, path):
        """Verify protected routes return 401/403 without auth token."""
        if method == "GET":
            response = client.get(path)
        elif method == "POST":
            response = client.post(path)

        assert response.status_code in [401, 403], (
            f"Route {method} {path} should require authentication "
            f"but returned {response.status_code}"
        )


# ============================================================================
# FRONTEND API CLIENT SYNC CHECK
# ============================================================================
# This section can be used to generate a report of API endpoints


def generate_api_report():
    """
    Generate a report comparing frontend expectations vs backend implementation.

    Run this function to get a detailed comparison:
        python -c "from tests.test_api_contract import generate_api_report; generate_api_report()"
    """
    from fastapi.testclient import TestClient

    from vriddhi.api.main import app

    client = TestClient(app)
    backend_routes = get_backend_routes(client)

    print("\n" + "=" * 70)
    print("API CONTRACT REPORT")
    print("=" * 70)

    # Check frontend routes against backend
    missing = []
    found = []

    for method, path, description in FRONTEND_EXPECTED_ROUTES:
        normalized = normalize_path(path)
        if (method, normalized) in backend_routes:
            found.append((method, path, description))
        else:
            missing.append((method, path, description))

    print(f"\n✅ FOUND: {len(found)} routes")
    print(f"❌ MISSING: {len(missing)} routes")

    if missing:
        print("\n" + "-" * 70)
        print("MISSING ROUTES (Frontend expects but Backend doesn't have):")
        print("-" * 70)
        for method, path, desc in missing:
            print(f"  {method:6} {path}")
            print(f"         └─ {desc}")

    # Find extra backend routes not in frontend list
    frontend_normalized = {(m, normalize_path(p)) for m, p, _ in FRONTEND_EXPECTED_ROUTES}
    extra_backend = backend_routes - frontend_normalized

    if extra_backend:
        print("\n" + "-" * 70)
        print("EXTRA BACKEND ROUTES (Backend has but Frontend doesn't use):")
        print("-" * 70)
        for method, path in sorted(extra_backend):
            print(f"  {method:6} {path}")

    print("\n" + "=" * 70)


if __name__ == "__main__":
    generate_api_report()
