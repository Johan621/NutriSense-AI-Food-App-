"""
database.py — Firestore client initialization and typed async helpers.
All Firestore operations are wrapped here so routers stay clean.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

from config import settings
from models.meal import MealAnalysis, MealEntry, MacroSummary
from models.user import UserGoal, UserProfile

logger = logging.getLogger(__name__)

# ── Firestore client (module-level singleton) ─────────────────────────────────
_db: firestore.AsyncClient | None = None


def get_db() -> firestore.AsyncClient:
    global _db
    if _db is None:
        _db = firestore.AsyncClient(project=settings.firestore_project_id)
    return _db


# ── Collection references ─────────────────────────────────────────────────────
def users_col() -> firestore.AsyncCollectionReference:
    return get_db().collection("users")


def meal_logs_col() -> firestore.AsyncCollectionReference:
    return get_db().collection("meal_logs")


def food_cache_col() -> firestore.AsyncCollectionReference:
    return get_db().collection("food_cache")


# ── User helpers ──────────────────────────────────────────────────────────────
async def get_user(uid: str) -> UserProfile | None:
    doc = await users_col().document(uid).get()
    if not doc.exists:
        return None
    data = doc.to_dict()
    return UserProfile(uid=uid, **data)


async def upsert_user(uid: str, data: dict[str, Any]) -> None:
    data["last_active"] = datetime.now(timezone.utc)
    await users_col().document(uid).set(data, merge=True)


# ── Goal helpers ──────────────────────────────────────────────────────────────
async def get_user_goals(uid: str) -> UserGoal | None:
    doc = await users_col().document(uid).collection("goals").document(uid).get()
    if not doc.exists:
        return None
    return UserGoal(**doc.to_dict())


async def set_user_goals(uid: str, goals: UserGoal) -> None:
    data = goals.model_dump()
    data["updated_at"] = datetime.now(timezone.utc)
    await users_col().document(uid).collection("goals").document(uid).set(data)


# ── Meal log helpers ──────────────────────────────────────────────────────────
async def log_meal(entry: MealEntry) -> str:
    """Save a MealEntry to Firestore. Returns the new document ID."""
    data = entry.model_dump(exclude={"id"})
    # Convert datetime to Firestore-friendly format
    data["logged_at"] = entry.logged_at
    doc_ref = meal_logs_col().document()
    await doc_ref.set(data)
    return doc_ref.id


async def get_todays_meals(uid: str, date_str: str) -> list[MealEntry]:
    """
    Fetch all meals logged by `uid` on `date_str` (format: YYYY-MM-DD).
    Uses a date range query on the logged_at field.
    """
    from datetime import date
    day = date.fromisoformat(date_str)
    start = datetime(day.year, day.month, day.day, 0, 0, 0, tzinfo=timezone.utc)
    end = datetime(day.year, day.month, day.day, 23, 59, 59, tzinfo=timezone.utc)

    query = (
        meal_logs_col()
        .where(filter=FieldFilter("user_id", "==", uid))
    )
    docs = query.stream()
    meals: list[MealEntry] = []
    async for doc in docs:
        data = doc.to_dict()
        logged_at = data.get("logged_at")
        
        # Filter by date in Python
        if logged_at and start <= logged_at <= end:
            meals.append(MealEntry(id=doc.id, **data))
    
    # Sort in Python to avoid Firestore composite index requirement
    meals.sort(key=lambda x: x.logged_at, reverse=True)
    return meals


async def get_meal_history(uid: str, days: int = 7) -> list[MealEntry]:
    """Fetch the last `days` days of meal logs for the user."""
    from datetime import timedelta
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    query = (
        meal_logs_col()
        .where(filter=FieldFilter("user_id", "==", uid))
    )
    docs = query.stream()
    meals: list[MealEntry] = []
    async for doc in docs:
        data = doc.to_dict()
        logged_at = data.get("logged_at")
        
        # Filter by history range in Python
        if logged_at and logged_at >= cutoff:
            meals.append(MealEntry(id=doc.id, **data))
    
    # Sort in Python to avoid index requirement
    meals.sort(key=lambda x: x.logged_at, reverse=True)
    return meals


async def delete_meal(meal_id: str) -> None:
    await meal_logs_col().document(meal_id).delete()


async def get_meal_by_id(meal_id: str) -> MealEntry | None:
    doc = await meal_logs_col().document(meal_id).get()
    if not doc.exists:
        return None
    return MealEntry(id=doc.id, **doc.to_dict())


# ── Food cache helpers ─────────────────────────────────────────────────────────
async def get_food_cache(normalized_name: str) -> MealAnalysis | None:
    doc = await food_cache_col().document(normalized_name).get()
    if not doc.exists:
        return None
    data = doc.to_dict()
    # Increment hit count asynchronously (fire-and-forget style)
    try:
        await food_cache_col().document(normalized_name).update(
            {"hit_count": firestore.Increment(1)}
        )
    except Exception:
        pass
    return MealAnalysis(**{k: v for k, v in data.items() if k in MealAnalysis.model_fields})


async def set_food_cache(normalized_name: str, analysis: MealAnalysis) -> None:
    data = analysis.model_dump()
    data["created_at"] = datetime.now(timezone.utc)
    data["hit_count"] = 0
    await food_cache_col().document(normalized_name).set(data)
