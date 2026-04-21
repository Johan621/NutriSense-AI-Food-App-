"""
services/nutrition_service.py — Macro aggregation, streak calculation,
goal progress utilities.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from models.meal import MacroSummary, MealEntry
from models.recommendation import StreakData, WeeklyStats
from models.user import UserGoal


def compute_macro_summary(date_str: str, meals: list[MealEntry]) -> MacroSummary:
    """Aggregate all meals for a given date into a MacroSummary."""
    if not meals:
        return MacroSummary(
            date=date_str,
            total_calories=0,
            total_protein_g=0.0,
            total_carbs_g=0.0,
            total_fat_g=0.0,
            total_fiber_g=0.0,
            meal_count=0,
            health_score_avg=0.0,
        )

    return MacroSummary(
        date=date_str,
        total_calories=sum(m.calories for m in meals),
        total_protein_g=round(sum(m.protein_g for m in meals), 1),
        total_carbs_g=round(sum(m.carbs_g for m in meals), 1),
        total_fat_g=round(sum(m.fat_g for m in meals), 1),
        total_fiber_g=round(sum(m.fiber_g for m in meals), 1),
        meal_count=len(meals),
        health_score_avg=round(
            sum(m.health_score for m in meals) / len(meals), 1
        ),
    )


def group_meals_by_date(meals: list[MealEntry]) -> dict[str, list[MealEntry]]:
    """Group a flat list of MealEntry objects by date string (YYYY-MM-DD)."""
    groups: dict[str, list[MealEntry]] = defaultdict(list)
    for meal in meals:
        logged_at = meal.logged_at
        if logged_at.tzinfo is None:
            logged_at = logged_at.replace(tzinfo=timezone.utc)
        date_str = logged_at.date().isoformat()
        groups[date_str].append(meal)
    return dict(groups)


def compute_weekly_stats(
    summaries: list[MacroSummary],
    goals: UserGoal,
) -> WeeklyStats:
    """Compute weekly statistics from a list of daily MacroSummary objects."""
    if not summaries:
        return WeeklyStats(
            avg_daily_calories=0.0,
            best_day=None,
            goal_adherence_pct=0.0,
            protein_hit_rate=0.0,
            days_analyzed=0,
        )

    avg_cal = sum(s.total_calories for s in summaries) / len(summaries)

    # Best day = highest average health score
    best = max(summaries, key=lambda s: s.health_score_avg)
    best_day = best.date if best.health_score_avg > 0 else None

    # Goal adherence: days within ±10% of calorie target
    cal_target = goals.daily_calorie_target
    adherent = sum(
        1
        for s in summaries
        if s.meal_count > 0
        and abs(s.total_calories - cal_target) / cal_target <= 0.10
    )
    total_days_with_meals = sum(1 for s in summaries if s.meal_count > 0)
    adherence_pct = (
        round((adherent / total_days_with_meals) * 100, 1)
        if total_days_with_meals
        else 0.0
    )

    # Protein hit rate
    protein_hits = sum(
        1
        for s in summaries
        if s.total_protein_g >= goals.protein_target_g and s.meal_count > 0
    )
    protein_hit_rate = (
        round((protein_hits / total_days_with_meals) * 100, 1)
        if total_days_with_meals
        else 0.0
    )

    return WeeklyStats(
        avg_daily_calories=round(avg_cal, 1),
        best_day=best_day,
        goal_adherence_pct=min(100.0, adherence_pct),
        protein_hit_rate=min(100.0, protein_hit_rate),
        days_analyzed=len(summaries),
    )


def compute_streak(daily_summaries: dict[str, MacroSummary]) -> StreakData:
    """
    Count current and longest streaks of consecutive days with at least 1 meal.
    A day with no meals logged breaks the streak.
    """
    today = date.today()
    current_streak = 0
    longest_streak = 0
    temp_streak = 0
    # Check back 365 days max
    for offset in range(365):
        d = (today - timedelta(days=offset)).isoformat()
        summary = daily_summaries.get(d)
        has_meal = summary is not None and summary.meal_count > 0
        if has_meal:
            if offset == 0 or current_streak > 0 or offset == current_streak:
                current_streak += 1
            temp_streak += 1
            longest_streak = max(longest_streak, temp_streak)
        else:
            if current_streak > 0 and offset > 0:
                # Gap found — stop counting current streak
                pass
            if offset < current_streak + 1:
                # Still in the current streak window
                pass
            temp_streak = 0

    # More accurate current streak
    current_streak = 0
    for offset in range(365):
        d = (today - timedelta(days=offset)).isoformat()
        summary = daily_summaries.get(d)
        if summary and summary.meal_count > 0:
            current_streak += 1
        else:
            break  # first gap breaks the current streak

    return StreakData(current_streak=current_streak, longest_streak=longest_streak)


def goal_progress_pct(actual: float, target: float) -> float:
    """Return percentage of goal met, clamped at 100."""
    if target <= 0:
        return 0.0
    return min(100.0, round((actual / target) * 100, 1))
