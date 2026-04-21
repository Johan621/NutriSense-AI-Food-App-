"""
models/meal.py — Pydantic v2 models for meal logging and analysis.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class MealAnalysis(BaseModel):
    """Raw analysis result from Gemini (or food cache)."""
    food_name: str
    calories: int
    protein_g: float = Field(..., ge=0)
    carbs_g: float = Field(..., ge=0)
    fat_g: float = Field(..., ge=0)
    fiber_g: float = Field(default=0.0, ge=0)
    health_score: int = Field(..., ge=1, le=10)
    tip: str


class MealEntry(BaseModel):
    """A fully logged meal stored in Firestore."""
    id: str | None = None
    user_id: str
    logged_at: datetime
    meal_type: Literal["breakfast", "lunch", "dinner", "snack"]
    raw_input: str
    food_name: str
    calories: int
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float = 0.0
    health_score: int = Field(..., ge=1, le=10)
    tip: str
    source: Literal["gemini", "cache"] = "gemini"


class MealLogRequest(BaseModel):
    """Incoming request body for logging a meal."""
    raw_input: str = Field(..., min_length=2, max_length=500)
    meal_type: Literal["breakfast", "lunch", "dinner", "snack"]


class MacroSummary(BaseModel):
    """Aggregated daily nutrition summary."""
    date: str
    total_calories: int
    total_protein_g: float
    total_carbs_g: float
    total_fat_g: float
    total_fiber_g: float
    meal_count: int
    health_score_avg: float
