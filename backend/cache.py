"""
cache.py — Redis client initialization and session/rate-limit helpers.
Falls back gracefully when Redis is not available (dev mode).
"""
from __future__ import annotations

import logging
from typing import Any

import redis.asyncio as aioredis

from config import settings

logger = logging.getLogger(__name__)

_redis: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis | None:
    """Return a Redis client, or None if Redis is unreachable (dev fallback)."""
    global _redis
    if _redis is not None:
        return _redis
    try:
        client = aioredis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=2,
        )
        await client.ping()
        _redis = client
        logger.info("Redis connected at %s", settings.redis_url)
        return _redis
    except Exception as exc:
        logger.warning("Redis unavailable (%s) — running without cache", exc)
        return None


async def close_redis() -> None:
    global _redis
    if _redis:
        await _redis.aclose()
        _redis = None


# ── Helpers ───────────────────────────────────────────────────────────────────

async def redis_get(key: str) -> str | None:
    r = await get_redis()
    if r is None:
        return None
    try:
        return await r.get(key)
    except Exception:
        return None


async def redis_set(key: str, value: Any, ex: int | None = None) -> None:
    r = await get_redis()
    if r is None:
        return
    try:
        await r.set(key, value, ex=ex)
    except Exception:
        pass


async def redis_incr(key: str, ex: int | None = None) -> int:
    """Increment a counter, optionally setting TTL on first creation."""
    r = await get_redis()
    if r is None:
        return 0
    try:
        val = await r.incr(key)
        if val == 1 and ex:
            await r.expire(key, ex)
        return val
    except Exception:
        return 0


async def redis_delete(key: str) -> None:
    r = await get_redis()
    if r is None:
        return
    try:
        await r.delete(key)
    except Exception:
        pass
