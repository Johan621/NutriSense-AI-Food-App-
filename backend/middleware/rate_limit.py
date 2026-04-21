"""
middleware/rate_limit.py — Redis sliding-window rate limiter.
60 requests per minute per authenticated user.
"""
from __future__ import annotations

from datetime import datetime, timezone

import structlog
from fastapi import HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from cache import redis_incr

logger = structlog.get_logger(__name__)

RATE_LIMIT = 60          # requests per window
WINDOW_SECONDS = 60      # 1 minute


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Sliding-window rate limiter keyed on `user_id` extracted from JWT sub.
    Skips rate-limiting for unauthenticated routes (e.g. /auth/google, /healthz).
    """

    EXEMPT_PATHS = {"/healthz", "/auth/google", "/auth/refresh", "/docs", "/openapi.json"}

    async def dispatch(self, request: Request, call_next):  # type: ignore[override]
        # Skip exempt paths
        if request.url.path in self.EXEMPT_PATHS:
            return await call_next(request)

        # Extract user_id from JWT (already validated by auth dependency in routes)
        user_id = _extract_user_id(request)
        if user_id is None:
            # Let the auth dependency handle unauthorized errors
            return await call_next(request)

        current_minute = datetime.now(timezone.utc).strftime("%Y%m%d%H%M")
        key = f"rl:{user_id}:{current_minute}"

        count = await redis_incr(key, ex=WINDOW_SECONDS * 2)
        remaining = max(0, RATE_LIMIT - count)

        if count > RATE_LIMIT:
            logger.warning("rate_limit_exceeded", user_id=user_id, count=count)
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Too many requests. Please slow down."},
                headers={
                    "X-RateLimit-Limit": str(RATE_LIMIT),
                    "X-RateLimit-Remaining": "0",
                    "Retry-After": "60",
                },
            )

        response: Response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(RATE_LIMIT)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response


def _extract_user_id(request: Request) -> str | None:
    """
    Peek at the Authorization header and decode the JWT `sub` without
    raising an exception (the actual verification happens in the route dependency).
    """
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None
    token = auth_header.removeprefix("Bearer ").strip()
    try:
        from jose import jwt as jose_jwt
        from config import settings
        payload = jose_jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"verify_exp": False},  # middleware only needs user_id
        )
        return payload.get("sub")
    except Exception:
        return None
