"""
services/gemini_service.py — All Gemini API calls with prompt templates,
caching, retry logic, and structured fallback responses.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

import httpx
import structlog

from config import settings
from models.meal import MealAnalysis, MealEntry
from models.recommendation import MealSuggestion
from models.user import UserGoal
from services import cache_service

logger = structlog.get_logger(__name__)

GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    f"{settings.gemini_model}:generateContent"
)

# ── Fallback suggestions per goal type ─────────────────────────────────────────
_FALLBACKS: dict[str, list[dict]] = {
    "lose_weight": [
        {"name": "Greek Yogurt Bowl", "why": "High protein, low calorie to hit your target", "calories_est": 180, "protein_est_g": 18.0, "prep_time_mins": 2, "meal_category": "Light", "emoji": "🥗"},
        {"name": "Grilled Chicken Salad", "why": "Lean protein to close your daily gap", "calories_est": 320, "protein_est_g": 35.0, "prep_time_mins": 15, "meal_category": "Balanced", "emoji": "🥙"},
        {"name": "Vegetable Soup", "why": "Filling fiber with minimal calories", "calories_est": 150, "protein_est_g": 6.0, "prep_time_mins": 10, "meal_category": "Light", "emoji": "🍲"},
    ],
    "build_muscle": [
        {"name": "Chicken & Rice", "why": "Classic muscle fuel — protein + carbs post-workout", "calories_est": 480, "protein_est_g": 42.0, "prep_time_mins": 20, "meal_category": "High Protein", "emoji": "🍗"},
        {"name": "Protein Shake + Banana", "why": "Fast protein hit to meet your daily target", "calories_est": 320, "protein_est_g": 30.0, "prep_time_mins": 2, "meal_category": "High Protein", "emoji": "🥤"},
        {"name": "Eggs & Whole Toast", "why": "Complete amino acids for muscle repair", "calories_est": 350, "protein_est_g": 24.0, "prep_time_mins": 10, "meal_category": "Balanced", "emoji": "🍳"},
    ],
    "maintain": [
        {"name": "Mixed Grain Bowl", "why": "Balanced macros to stay on track today", "calories_est": 400, "protein_est_g": 18.0, "prep_time_mins": 10, "meal_category": "Balanced", "emoji": "🥣"},
        {"name": "Stir-fried Veggies & Tofu", "why": "Nutrient-dense and satisfying", "calories_est": 300, "protein_est_g": 15.0, "prep_time_mins": 15, "meal_category": "Balanced", "emoji": "🥦"},
        {"name": "Lentil Soup", "why": "Fiber and protein to round out your day", "calories_est": 280, "protein_est_g": 14.0, "prep_time_mins": 20, "meal_category": "Balanced", "emoji": "🍵"},
    ],
    "eat_healthier": [
        {"name": "Berry Smoothie Bowl", "why": "Antioxidant-rich to boost your health score today", "calories_est": 250, "protein_est_g": 8.0, "prep_time_mins": 5, "meal_category": "Light", "emoji": "🫐"},
        {"name": "Quinoa Salad", "why": "Complete protein with plenty of micronutrients", "calories_est": 360, "protein_est_g": 14.0, "prep_time_mins": 15, "meal_category": "Balanced", "emoji": "🥗"},
        {"name": "Baked Salmon & Broccoli", "why": "Omega-3s and fiber — great health score booster", "calories_est": 420, "protein_est_g": 38.0, "prep_time_mins": 25, "meal_category": "High Protein", "emoji": "🐟"},
    ],
}


async def _call_gemini(system_prompt: str, user_prompt: str, timeout: float = 15.0) -> str:
    """Raw Gemini REST call. Returns the text content of the first candidate."""
    # Using the most compatible payload format
    full_prompt = f"SYSTEM: {system_prompt}\n\nUSER: {user_prompt}"
    payload = {
        "contents": [{"parts": [{"text": full_prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "maxOutputTokens": 1024,
        },
    }
    headers = {"Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            GEMINI_URL,
            params={"key": settings.clean_gemini_api_key},
            json=payload,
            headers=headers
        )
        resp.raise_for_status()
    data = resp.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]


def _strip_json_markdown(text: str) -> str:
    """Remove ```json ... ``` fences if Gemini wraps output in markdown."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove first and last fence lines
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    return text.strip()


# ── analyze_meal ───────────────────────────────────────────────────────────────

ANALYZE_SYSTEM = (
    "You are a nutrition analyst. Respond ONLY with valid JSON. "
    "No markdown, no explanation, no preamble. "
    "If the food is ambiguous, estimate for a standard single serving."
)

ANALYZE_USER_TMPL = """Analyze this meal input: '{raw_input}'
Dietary context: {restriction}
Return this exact JSON structure:
{{
  "food_name": "<string: clean normalized name>",
  "calories": <integer>,
  "protein_g": <float, 1 decimal>,
  "carbs_g": <float, 1 decimal>,
  "fat_g": <float, 1 decimal>,
  "fiber_g": <float, 1 decimal>,
  "health_score": <integer 1-10>,
  "tip": "<string: max 80 chars, actionable advice>"
}}"""


async def analyze_meal(raw_input: str, restriction: str = "none") -> tuple[MealAnalysis, str]:
    """
    Analyze a meal input using Gemini with Firestore food cache.
    Returns (MealAnalysis, source) where source is 'gemini' or 'cache'.
    """
    # ── Cache check ────────────────────────────────────────────────────────
    cached, cache_key = await cache_service.get_cached_analysis(raw_input)
    if cached is not None:
        logger.info("food_cache_hit", key=cache_key)
        return cached, "cache"

    # ── Gemini call ────────────────────────────────────────────────────────
    user_prompt = ANALYZE_USER_TMPL.format(raw_input=raw_input, restriction=restriction)

    try:
        # 1. First attempt
        raw_text = await _call_gemini(ANALYZE_SYSTEM, user_prompt)
        analysis = _try_parse_analysis(raw_text)
        
        if analysis is None:
            # 2. Retry with stricter prompt
            logger.warning("gemini_parse_error_retry", raw_input=raw_input)
            strict_prompt = user_prompt + "\n\nCRITICAL: Output raw JSON only, nothing else."
            try:
                raw_text2 = await _call_gemini(ANALYZE_SYSTEM, strict_prompt)
                analysis = _try_parse_analysis(raw_text2)
            except Exception:
                pass

        if analysis:
            await cache_service.store_analysis(raw_input, analysis)
            return analysis, "gemini"

    except Exception as exc:
        logger.error("gemini_analysis_failure", error=str(exc))

    # 3. Final Fallback (Safe)
    analysis = _fallback_analysis(raw_input)
    return analysis, "gemini"


def _try_parse_analysis(text: str) -> MealAnalysis | None:
    try:
        data = json.loads(_strip_json_markdown(text))
        return MealAnalysis(**data)
    except Exception:
        return None


def _fallback_analysis(raw_input: str) -> MealAnalysis:
    return MealAnalysis(
        food_name=raw_input[:50],
        calories=300,
        protein_g=15.0,
        carbs_g=35.0,
        fat_g=10.0,
        fiber_g=3.0,
        health_score=5,
        tip="AI Analysis failed — using default values. Try a more specific description.",
    )


# ── get_recommendations ─────────────────────────────────────────────────────────

SUGGEST_SYSTEM = (
    "You are a smart meal advisor. Respond ONLY with a valid JSON array. "
    "No markdown. Prioritize practical, real-world meal options."
)

SUGGEST_USER_TMPL = """User profile:
  - Goal: {goal_type}
  - Restriction: {restriction}
  - Daily targets: {calorie_target} kcal, {protein_target}g protein

Today's meals so far:
{meals_json}

Current hour: {hour}:00
Remaining calories today: {remaining_cal} kcal
Remaining protein today: {remaining_protein}g

Suggest exactly 3 meals appropriate for this time of day.
Return a JSON array of 3 objects:
[
  {{
    "name": "<string>",
    "why": "<string: max 100 chars, reason specific to their gap today>",
    "calories_est": <integer>,
    "protein_est_g": <float>,
    "prep_time_mins": <integer>,
    "meal_category": "<string e.g. High Protein, Light, Balanced>",
    "emoji": "<single emoji>"
  }}
]"""


async def get_recommendations(
    meals_today: list[MealEntry],
    goals: UserGoal,
    hour: int,
) -> list[MealSuggestion]:
    """
    Generate personalized meal suggestions.
    Guaranteed to return at least fallback suggestions.
    """
    try:
        consumed_cal = sum(m.calories for m in meals_today)
        consumed_protein = sum(m.protein_g for m in meals_today)
        remaining_cal = max(0, goals.daily_calorie_target - consumed_cal)
        remaining_protein = max(0, goals.protein_target_g - consumed_protein)

        meals_json = json.dumps(
            [
                {
                    "meal_type": m.meal_type,
                    "food_name": m.food_name,
                    "calories": m.calories,
                    "protein_g": m.protein_g,
                }
                for m in meals_today
            ],
            indent=2,
        )

        user_prompt = SUGGEST_USER_TMPL.format(
            goal_type=goals.goal_type,
            restriction=goals.dietary_restriction,
            calorie_target=goals.daily_calorie_target,
            protein_target=goals.protein_target_g,
            meals_json=meals_json or "  (no meals logged yet today)",
            hour=hour,
            remaining_cal=remaining_cal,
            remaining_protein=f"{remaining_protein:.1f}",
        )

        raw_text = await _call_gemini(SUGGEST_SYSTEM, user_prompt)
        suggestions = _try_parse_suggestions(raw_text)
        if suggestions:
            return suggestions
            
    except Exception as exc:
        logger.error("gemini_analysis_error", text=raw_text, error=str(exc))
        return MealAnalysis(
            food_name=raw_text,
            calories=300,
            protein_g=15,
            carbs_g=35,
            fat_g=10,
            fiber_g=3,
            health_score=5,
            tip=f"AI Error: {str(exc)} — using default values.",
            source="fallback"
        )

    # Safe Fallback
    fallback_data = _FALLBACKS.get(goals.goal_type, _FALLBACKS["maintain"])
    return [MealSuggestion(**s) for s in fallback_data]


def _try_parse_suggestions(text: str) -> list[MealSuggestion] | None:
    try:
        data = json.loads(_strip_json_markdown(text))
        if not isinstance(data, list):
            return None
        return [MealSuggestion(**item) for item in data[:3]]
    except Exception:
        return None
