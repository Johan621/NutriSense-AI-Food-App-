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

    try:
        # 1. Safe Timezone handling
        try:
            from zoneinfo import ZoneInfo
            local_now = datetime.now(tz=ZoneInfo(body.timezone))
        except Exception:
            local_now = datetime.now(timezone.utc)
        
        hour = local_now.hour
        date_str = local_now.date().isoformat()

        # 2. Resilient Database fetch
        try:
            meals_today = await database.get_todays_meals(uid, date_str)
            goals = await database.get_user_goals(uid) or UserGoal()
        except Exception as db_exc:
            logger.warning("suggest_db_error", error=str(db_exc))
            meals_today = []
            goals = UserGoal()

        # 3. Resilient AI / Fallback call
        suggestions = await gemini_service.get_recommendations(meals_today, goals, hour)
        return suggestions

    except Exception as final_exc:
        logger.error("suggest_critical_failure", error=str(final_exc))
        # Absolute Emergency Fallback (Hardcoded)
        return [
            MealSuggestion(name="Greek Yogurt & Berries", why="High protein and refreshing", calories_est=250, protein_est_g=20, prep_time_mins=5, meal_category="Light", emoji="🥣"),
            MealSuggestion(name="Grilled Chicken Salad", why="Balanced and filling", calories_est=450, protein_est_g=35, prep_time_mins=15, meal_category="High Protein", emoji="🥗"),
            MealSuggestion(name="Almonds & Fruit", why="Quick energy boost", calories_est=200, protein_est_g=6, prep_time_mins=2, meal_category="Snack", emoji="🍎")
        ]
