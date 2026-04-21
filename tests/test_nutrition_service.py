"""
tests/test_nutrition_service.py — Unit tests for nutrition_service.py.
Pure functions, no mocking needed.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from backend.models.meal import MealEntry, MacroSummary
from backend.models.user import UserGoal
from backend.services.nutrition_service import (
    compute_macro_summary,
    compute_streak,
    goal_progress_pct,
)


def _make_meal(**kwargs) -> MealEntry:
    defaults = dict(
        user_id="u1",
        logged_at=datetime.now(timezone.utc),
        meal_type="lunch",
        raw_input="chicken",
        food_name="Chicken",
        calories=300,
        protein_g=30.0,
        carbs_g=10.0,
        fat_g=8.0,
        fiber_g=2.0,
        health_score=8,
        tip="Good choice.",
    )
    defaults.update(kwargs)
    return MealEntry(**defaults)


# ── Test 1: compute_macro_summary sums calories ───────────────────────────────

def test_compute_macro_summary_sums_calories():
    meals = [
        _make_meal(calories=400, protein_g=35.0, carbs_g=50.0, fat_g=10.0, health_score=7),
        _make_meal(calories=600, protein_g=25.0, carbs_g=80.0, fat_g=15.0, health_score=5),
        _make_meal(calories=200, protein_g=10.0, carbs_g=30.0, fat_g=5.0, health_score=9),
    ]
    summary = compute_macro_summary("2024-01-15", meals)
    assert summary.total_calories == 1200
    assert summary.total_protein_g == 70.0
    assert summary.meal_count == 3


# ── Test 2: compute_macro_summary averages health_score ──────────────────────

def test_compute_macro_summary_averages_health_score():
    meals = [
        _make_meal(health_score=6),
        _make_meal(health_score=8),
        _make_meal(health_score=10),
    ]
    summary = compute_macro_summary("2024-01-15", meals)
    # (6 + 8 + 10) / 3 = 8.0
    assert summary.health_score_avg == 8.0


# ── Test 3: compute_streak returns 0 when no meals in last 2 days ─────────────

def test_compute_streak_zero_when_no_recent_meals():
    from datetime import date, timedelta
    # Only have a meal from 3 days ago
    old_date = (date.today() - timedelta(days=3)).isoformat()
    summaries = {
        old_date: MacroSummary(
            date=old_date,
            total_calories=500,
            total_protein_g=30.0,
            total_carbs_g=60.0,
            total_fat_g=15.0,
            total_fiber_g=5.0,
            meal_count=2,
            health_score_avg=7.0,
        )
    }
    streak = compute_streak(summaries)
    assert streak.current_streak == 0


# ── Test 4: compute_streak counts consecutive days ────────────────────────────

def test_compute_streak_consecutive_days():
    from datetime import date, timedelta
    today = date.today()
    summaries = {}
    for i in range(5):
        d = (today - timedelta(days=i)).isoformat()
        summaries[d] = MacroSummary(
            date=d,
            total_calories=1800,
            total_protein_g=100.0,
            total_carbs_g=200.0,
            total_fat_g=60.0,
            total_fiber_g=25.0,
            meal_count=3,
            health_score_avg=7.5,
        )
    streak = compute_streak(summaries)
    assert streak.current_streak == 5


# ── Test 5: goal_progress_pct clamps at 100 when over target ──────────────────

def test_goal_progress_pct_clamps_at_100():
    # 2400 calories consumed, 2000 target → 120% → clamped to 100
    result = goal_progress_pct(2400.0, 2000.0)
    assert result == 100.0


def test_goal_progress_pct_normal():
    result = goal_progress_pct(1500.0, 2000.0)
    assert result == 75.0


def test_goal_progress_pct_zero_target():
    result = goal_progress_pct(500.0, 0.0)
    assert result == 0.0
