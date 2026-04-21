"""
routers/stats_router.py — Weekly statistics and streak endpoints.
"""
from __future__ import annotations

import structlog
from fastapi import APIRouter, Depends

import database
from auth import get_current_user
from models.recommendation import StreakData, WeeklyStats
from services import nutrition_service

router = APIRouter(prefix="/stats", tags=["stats"])
logger = structlog.get_logger(__name__)


@router.get("/weekly", response_model=WeeklyStats)
async def weekly_stats(
    current_user: dict = Depends(get_current_user),
) -> WeeklyStats:
    """
    Compute weekly aggregates: avg calories, best day, goal adherence, protein hit rate.
    """
    uid: str = current_user["sub"]
    goals = await database.get_user_goals(uid)

    from models.user import UserGoal
    if goals is None:
        goals = UserGoal()

    meals = await database.get_meal_history(uid, days=7)
    grouped = nutrition_service.group_meals_by_date(meals)
    summaries = [
        nutrition_service.compute_macro_summary(date_str, day_meals)
        for date_str, day_meals in grouped.items()
    ]
    return nutrition_service.compute_weekly_stats(summaries, goals)


@router.get("/streaks", response_model=StreakData)
async def streaks(
    current_user: dict = Depends(get_current_user),
) -> StreakData:
    """Return current and longest meal-logging streaks."""
    uid: str = current_user["sub"]
    meals = await database.get_meal_history(uid, days=365)
    grouped = nutrition_service.group_meals_by_date(meals)
    summaries = {
        date_str: nutrition_service.compute_macro_summary(date_str, day_meals)
        for date_str, day_meals in grouped.items()
    }
    return nutrition_service.compute_streak(summaries)
