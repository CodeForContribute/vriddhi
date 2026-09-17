"""
The strict optimization rate limit must apply to submissions only.

It used to cover every /optimize path, so the status endpoint the UI polls
while a job runs counted against a 10/minute budget: watching your own
optimization was enough to rate-limit yourself out of seeing the result.
"""

from vriddhi.api.middleware.rate_limit import RateLimitMiddleware


def middleware() -> RateLimitMiddleware:
    return RateLimitMiddleware(
        app=None, requests_per_minute=100, optimization_requests_per_minute=10
    )


def test_submitting_an_optimization_uses_the_strict_limit():
    mw = middleware()
    assert mw._get_limit_for_path("/api/v1/optimize/", "POST") == 10


def test_polling_job_status_uses_the_general_limit():
    mw = middleware()
    job = "/api/v1/optimize/7f3a1b2c-0000-0000-0000-000000000000"
    assert mw._get_limit_for_path(f"{job}/status", "GET") == 100
    assert mw._get_limit_for_path(f"{job}/result", "GET") == 100
    assert mw._get_limit_for_path(job, "GET") == 100


def test_other_endpoints_are_unaffected():
    mw = middleware()
    assert mw._get_limit_for_path("/api/v1/portfolio/", "GET") == 100
    assert mw._get_limit_for_path("/api/v1/backtest", "POST") == 10
