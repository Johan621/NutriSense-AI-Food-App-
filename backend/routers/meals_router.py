"""
routers/meals_router.py — Meal logging, retrieval, and deletion endpoints.
"""
from __future__ import annotations

from datetime import datetime, timezone

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

import database
from auth import get_current_user
from models.meal import MacroSummary, MealEntry, MealLogRequest
from models.user import UserGoal
from services import gemini_service, nutrition_service

router = APIRouter(prefix="/meals", tags=["meals"])
logger = structlog.get_logger(__name__)


class TodayResponse(dict):
    pass  # typed as dict, validated below


@router.post("", status_code=status.HTTP_201_CREATED, response_model=MealEntry)
async def log_meal(
    body: MealLogRequest,
    current_user: dict = Depends(get_current_user),
) -> MealEntry:
    """Analyze a meal via Gemini (with cache) and persist it."""
    uid: str = current_user["sub"]

    # Get user's dietary restriction
    goals = await database.get_user_goals(uid)
    restriction = goals.dietary_restriction if goals else "none"

    # Gemini analysis (cache-first)
    analysis, source = await gemini_service.analyze_meal(body.raw_input, restriction)

    # Build full MealEntry
    entry = MealEntry(
        user_id=uid,
        logged_at=datetime.now(timezone.utc),
        meal_type=body.meal_type,
        raw_input=body.raw_input,
        food_name=analysis.food_name,
        calories=analysis.calories,
        protein_g=analysis.protein_g,
        carbs_g=analysis.carbs_g,
        fat_g=analysis.fat_g,
        fiber_g=analysis.fiber_g,
        health_score=analysis.health_score,
        tip=analysis.tip,
        source=source,  # type: ignore[arg-type]
    )

    doc_id = await database.log_meal(entry)
    entry.id = doc_id

    logger.info("meal_logged", uid=uid, food=analysis.food_name, source=source)
    return entry


@router.get("/today")
async def get_today(
    tz: str = Query(default="UTC", description="IANA timezone string e.g. Asia/Kolkata"),
    current_user: dict = Depends(get_current_user),
) -> dict:
    """Return today's meals + MacroSummary + UserGoal for the current user."""
    uid: str = current_user["sub"]

    # Compute today's date in the user's timezone
    try:
        try:
            from zoneinfo import ZoneInfo
            local_now = datetime.now(tz=ZoneInfo(tz))
        except Exception:
            local_now = datetime.now(timezone.utc)

        date_str = local_now.date().isoformat()
        meals = await database.get_todays_meals(uid, date_str)
        goals = await database.get_user_goals(uid)

        summary = MacroSummary(
            date=date_str,
            total_calories=sum(m.calories for m in meals),
            total_protein_g=sum(m.protein_g for m in meals),
            total_carbs_g=sum(m.carbs_g for m in meals),
            total_fat_g=sum(m.fat_g for m in meals),
            total_fiber_g=sum(m.fiber_g for m in meals),
            meal_count=len(meals),
            health_score_avg=sum(m.health_score for m in meals) / len(meals) if meals else 0
        )
        return {
            "meals": [m.model_dump() for m in meals],
            "summary": summary.model_dump(),
            "goals": goals.model_dump() if goals else None
        }
    except Exception as exc:
        logger.error("get_today_failed", error=str(exc))
        return {"meals": [], "summary": MacroSummary(date="unknown", total_calories=0, total_protein_g=0, total_carbs_g=0, total_fat_g=0, total_fiber_g=0, meal_count=0, health_score_avg=0).model_dump(), "goals": None}


@router.get("/history")
async def get_history(
    days: int = Query(default=7, ge=1, le=30),
    current_user: dict = Depends(get_current_user),
) -> list[dict]:
    """Return MacroSummary per day for the last N days."""
    uid: str = current_user["sub"]
    meals = await database.get_meal_history(uid, days)
    grouped = nutrition_service.group_meals_by_date(meals)

    summaries = [
        nutrition_service.compute_macro_summary(date_str, day_meals).model_dump()
        for date_str, day_meals in sorted(grouped.items(), reverse=True)
    ]
    return summaries


@router.delete("/{meal_id}")
async def delete_meal(
    meal_id: str,
    current_user: dict = Depends(get_current_user),
) -> Response:
    """Delete a meal. Verifies ownership before deleting."""
    uid: str = current_user["sub"]
    meal = await database.get_meal_by_id(meal_id)

    if meal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Meal not found")
    if meal.user_id != uid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not own this meal",
        )

    await database.delete_meal(meal_id)
    logger.info("meal_deleted", uid=uid, meal_id=meal_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
