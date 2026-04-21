"""
routers/suggest_router.py — AI-powered meal recommendation endpoint.
"""
from __future__ import annotations

from datetime import datetime, timezone

import structlog
from fastapi import APIRouter, Depends
from pydantic import BaseModel

import database
from auth import get_current_user
from models.recommendation import MealSuggestion
from models.user import UserGoal
from services import gemini_service

router = APIRouter(prefix="/suggest", tags=["suggest"])
logger = structlog.get_logger(__name__)


class SuggestRequest(BaseModel):
    timezone: str = "UTC"


@router.post("", response_model=list[MealSuggestion])
async def get_suggestions(
    body: SuggestRequest,
    current_user: dict = Depends(get_current_user),
) -> list[MealSuggestion]:
    """
    Generate 3 personalized meal suggestions based on the user's progress today.
    """
    uid: str = current_user["sub"]

    # Compute current hour in user's timezone
    try:
        from zoneinfo import ZoneInfo
        local_now = datetime.now(tz=ZoneInfo(body.timezone))
    except Exception:
        local_now = datetime.now(timezone.utc)

    hour = local_now.hour
    date_str = local_now.date().isoformat()

    # Fetch today's meals and user goals
    meals_today = await database.get_todays_meals(uid, date_str)
    goals = await database.get_user_goals(uid) or UserGoal()

    suggestions = await gemini_service.get_recommendations(meals_today, goals, hour)
    logger.info(
        "suggestions_generated",
        uid=uid,
        hour=hour,
        meal_count=len(meals_today),
    )
    return suggestions
