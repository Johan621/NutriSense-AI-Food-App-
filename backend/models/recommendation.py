"""
models/recommendation.py — Pydantic v2 models for AI meal suggestions.
"""
from __future__ import annotations

from pydantic import BaseModel, Field


class MealSuggestion(BaseModel):
    name: str
    why: str = Field(..., max_length=150)
    calories_est: int
    protein_est_g: float
    prep_time_mins: int
    meal_category: str
    emoji: str


class RecommendationSet(BaseModel):
    suggestions: list[MealSuggestion]
    generated_at: str  # ISO timestamp


class WeeklyStats(BaseModel):
    avg_daily_calories: float
    best_day: str | None          # date string with highest avg health score
    goal_adherence_pct: float     # % of days within 10% of calorie target
    protein_hit_rate: float       # % of days meeting protein target
    days_analyzed: int


class StreakData(BaseModel):
    current_streak: int
    longest_streak: int
