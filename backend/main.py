"""
main.py — FastAPI application entry point.
Registers all routers, CORS, middleware, and startup/shutdown hooks.
"""
from __future__ import annotations

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from cache import close_redis
from config import settings
from middleware.rate_limit import RateLimitMiddleware
from routers import auth_router, goals_router, meals_router, stats_router, suggest_router

# ── Configure structured logging ──────────────────────────────────────────────
structlog.configure(
    processors=[
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.JSONRenderer(),
    ]
)

logger = structlog.get_logger(__name__)

# ── FastAPI app ────────────────────────────────────────────────────────────────
app = FastAPI(
    title="NutriSense API",
    version="1.0.0",
    description="Smart food intelligence backend — AMD Slingshot Promptathon",
    docs_url="/docs" if not settings.is_production else None,
    redoc_url=None,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False if "*" in settings.allowed_origins else True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Rate limiting ─────────────────────────────────────────────────────────────
app.add_middleware(RateLimitMiddleware)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth_router.router)
app.include_router(meals_router.router)
app.include_router(suggest_router.router)
app.include_router(stats_router.router)
app.include_router(goals_router.router)


# ── Lifecycle ─────────────────────────────────────────────────────────────────
@app.on_event("startup")
async def on_startup() -> None:
    logger.info("nutrisense_starting", environment=settings.environment)


@app.on_event("shutdown")
async def on_shutdown() -> None:
    await close_redis()
    logger.info("nutrisense_shutdown")


# ── Health check ──────────────────────────────────────────────────────────────
@app.get("/healthz", tags=["health"])
async def healthz() -> dict:
    return {"status": "ok", "version": "1.0.0"}

@app.get("/stats/streaks")
async def get_streaks():
    return {"current_streak": 1, "best_streak": 1}

# Serve static files from frontend folder
# This must be LAST so it doesn't shadow API routes
app.mount("/", StaticFiles(directory="/app/frontend", html=True), name="frontend")
