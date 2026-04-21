"""
routers/goals_router.py — User goal get/update endpoints.
"""
from __future__ import annotations

import structlog
from fastapi import APIRouter, Depends
from datetime import datetime, timezone

import database
from auth import get_current_user
from models.user import UserGoal, UserGoalUpdate

router = APIRouter(prefix="/goals", tags=["goals"])
logger = structlog.get_logger(__name__)


@router.get("", response_model=UserGoal)
async def get_goals(
    current_user: dict = Depends(get_current_user),
) -> UserGoal:
    """Return the current user's nutrition goals (defaults if not set)."""
    uid: str = current_user["sub"]
    goals = await database.get_user_goals(uid)
    return goals or UserGoal()


@router.put("", response_model=UserGoal)
async def update_goals(
    body: UserGoalUpdate,
    current_user: dict = Depends(get_current_user),
) -> UserGoal:
    """Update (partial or full) user goals and persist to Firestore."""
    uid: str = current_user["sub"]
    existing = await database.get_user_goals(uid) or UserGoal()

    # Apply partial updates
    updates = body.model_dump(exclude_none=True)
    updated = existing.model_copy(update=updates)
    updated.updated_at = datetime.now(timezone.utc)

    await database.set_user_goals(uid, updated)
    logger.info("goals_updated", uid=uid, goals=updates)
    return updated
