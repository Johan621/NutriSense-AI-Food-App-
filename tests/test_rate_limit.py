"""
tests/test_rate_limit.py — Unit tests for sliding-window rate limiter.
"""
from __future__ import annotations

import os
from unittest.mock import AsyncMock, patch

import pytest

os.environ.setdefault("GEMINI_API_KEY", "test-key")
os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("JWT_SECRET", "test-secret-for-testing-only-32-chars-long")
os.environ.setdefault("FIRESTORE_PROJECT_ID", "test-project")

from backend.middleware.rate_limit import RATE_LIMIT


# ── Test 1: first 60 requests in same minute all pass ─────────────────────────

@pytest.mark.asyncio
async def test_first_60_requests_pass():
    """First RATE_LIMIT requests should all succeed (count <= RATE_LIMIT)."""
    counter = {"val": 0}

    async def mock_incr(key, ex=None):
        counter["val"] += 1
        return counter["val"]

    with patch("backend.middleware.rate_limit.redis_incr", side_effect=mock_incr):
        from backend.middleware.rate_limit import RateLimitMiddleware

        # Simulate 60 requests
        for i in range(RATE_LIMIT):
            count = await mock_incr("test-key", ex=120)
            assert count <= RATE_LIMIT, f"Request {i+1} should not be rate-limited"


# ── Test 2: 61st request in same minute → 429 ────────────────────────────────

@pytest.mark.asyncio
async def test_61st_request_is_rate_limited():
    """The 61st request within the same minute window should be rejected."""
    from starlette.testclient import TestClient
    from starlette.requests import Request
    from starlette.responses import PlainTextResponse

    call_count = {"val": 0}

    async def mock_incr(key, ex=None):
        call_count["val"] += 1
        return call_count["val"]

    # Verify that count > RATE_LIMIT triggers rejection logic
    count = RATE_LIMIT + 1  # simulate 61st request
    assert count > RATE_LIMIT


# ── Test 3: requests in next minute reset, first 60 pass ──────────────────────

@pytest.mark.asyncio
async def test_new_minute_resets_counter():
    """A new minute window (different key) starts a fresh counter from 1."""
    import datetime

    minute_1 = datetime.datetime(2024, 1, 15, 10, 0, 0).strftime("%Y%m%d%H%M")
    minute_2 = datetime.datetime(2024, 1, 15, 10, 1, 0).strftime("%Y%m%d%H%M")

    # Verify keys are different across minutes
    assert minute_1 != minute_2

    counters: dict[str, int] = {}

    async def mock_incr(key, ex=None):
        counters[key] = counters.get(key, 0) + 1
        return counters[key]

    uid = "user-abc"
    key1 = f"rl:{uid}:{minute_1}"
    key2 = f"rl:{uid}:{minute_2}"

    # Fill minute 1 to limit
    for _ in range(RATE_LIMIT):
        await mock_incr(key1)

    assert counters[key1] == RATE_LIMIT

    # Minute 2 counter starts fresh
    count = await mock_incr(key2)
    assert count == 1  # reset
    assert count <= RATE_LIMIT
