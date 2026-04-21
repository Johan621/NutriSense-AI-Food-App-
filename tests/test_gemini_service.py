"""
tests/test_gemini_service.py — Unit tests for GeminiService.
Mocks httpx.AsyncClient to avoid real API calls.
"""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from backend.models.meal import MealAnalysis, MealEntry
from backend.models.user import UserGoal


# ── Fixtures ─────────────────────────────────────────────────────────────────

VALID_ANALYSIS_JSON = {
    "food_name": "Grilled Chicken Breast",
    "calories": 280,
    "protein_g": 42.0,
    "carbs_g": 0.0,
    "fat_g": 8.5,
    "fiber_g": 0.0,
    "health_score": 9,
    "tip": "Great lean protein choice — add veggies for fiber.",
}

VALID_SUGGESTIONS_JSON = [
    {
        "name": "Quinoa Bowl",
        "why": "Covers your remaining 200 kcal gap perfectly",
        "calories_est": 200,
        "protein_est_g": 10.0,
        "prep_time_mins": 10,
        "meal_category": "Balanced",
        "emoji": "🥗",
    },
    {
        "name": "Greek Yogurt",
        "why": "Protein boost to hit your 30g remaining",
        "calories_est": 120,
        "protein_est_g": 15.0,
        "prep_time_mins": 1,
        "meal_category": "Light",
        "emoji": "🥛",
    },
    {
        "name": "Lentil Soup",
        "why": "Fiber-rich evening option",
        "calories_est": 250,
        "protein_est_g": 14.0,
        "prep_time_mins": 20,
        "meal_category": "Balanced",
        "emoji": "🍵",
    },
]


def _make_gemini_response(content: str) -> MagicMock:
    """Build a mock httpx Response with a Gemini-shaped JSON body."""
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {
        "candidates": [
            {"content": {"parts": [{"text": content}]}}
        ]
    }
    return mock_resp


# ── Test 1: valid JSON response parses correctly ──────────────────────────────

@pytest.mark.asyncio
async def test_analyze_meal_parses_valid_json():
    """analyze_meal() should correctly parse a valid Gemini JSON response."""
    # Ensure cache miss
    with (
        patch("services.cache_service.get_cached_analysis", new_callable=AsyncMock, return_value=(None, "grilled chicken breast")),
        patch("services.cache_service.store_analysis", new_callable=AsyncMock),
        patch("httpx.AsyncClient") as mock_client_cls,
    ):
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.post = AsyncMock(return_value=_make_gemini_response(json.dumps(VALID_ANALYSIS_JSON)))
        mock_client_cls.return_value = mock_client

        from backend.services.gemini_service import analyze_meal
        analysis, source = await analyze_meal("grilled chicken breast")

    assert isinstance(analysis, MealAnalysis)
    assert analysis.food_name == "Grilled Chicken Breast"
    assert analysis.calories == 280
    assert analysis.protein_g == 42.0
    assert analysis.health_score == 9
    assert source == "gemini"


# ── Test 2: retry once on JSON parse error ────────────────────────────────────

@pytest.mark.asyncio
async def test_analyze_meal_retries_on_parse_error():
    """analyze_meal() retries with a stricter prompt when first response is invalid JSON."""
    invalid_text = "Sorry, I cannot provide that information."
    valid_text = json.dumps(VALID_ANALYSIS_JSON)

    call_count = 0

    async def mock_post(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return _make_gemini_response(invalid_text)
        return _make_gemini_response(valid_text)

    with (
        patch("services.cache_service.get_cached_analysis", new_callable=AsyncMock, return_value=(None, "pizza")),
        patch("services.cache_service.store_analysis", new_callable=AsyncMock),
        patch("httpx.AsyncClient") as mock_client_cls,
    ):
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.post = mock_post
        mock_client_cls.return_value = mock_client

        from backend.services import gemini_service
        # Reset module to avoid cached state
        import importlib
        importlib.reload(gemini_service)

        from backend.services.gemini_service import analyze_meal
        analysis, source = await analyze_meal("pizza")

    assert call_count == 2  # retried once
    assert analysis.food_name == "Grilled Chicken Breast"


# ── Test 3: fallback on timeout ────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_analyze_meal_returns_fallback_on_timeout():
    """analyze_meal() returns a fallback MealAnalysis when Gemini times out."""
    with (
        patch("services.cache_service.get_cached_analysis", new_callable=AsyncMock, return_value=(None, "burger")),
        patch("services.cache_service.store_analysis", new_callable=AsyncMock),
        patch("httpx.AsyncClient") as mock_client_cls,
    ):
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.post = AsyncMock(side_effect=httpx.TimeoutException("timeout"))
        mock_client_cls.return_value = mock_client

        from backend.services.gemini_service import analyze_meal
        analysis, source = await analyze_meal("burger")

    # Fallback returns a valid MealAnalysis with default values
    assert isinstance(analysis, MealAnalysis)
    assert analysis.calories == 300  # fallback default
    assert source == "gemini"


# ── Test 4: get_recommendations includes remaining macros in prompt ──────────

@pytest.mark.asyncio
async def test_get_recommendations_correct_prompt():
    """get_recommendations() should compute remaining macros and pass them to Gemini."""
    from backend.models.meal import MealEntry
    from datetime import datetime, timezone

    meals = [
        MealEntry(
            user_id="u1",
            logged_at=datetime.now(timezone.utc),
            meal_type="breakfast",
            raw_input="oats",
            food_name="Oatmeal",
            calories=350,
            protein_g=12.0,
            carbs_g=55.0,
            fat_g=6.0,
            health_score=8,
            tip="Good fiber choice.",
        )
    ]
    goals = UserGoal(
        goal_type="build_muscle",
        dietary_restriction="none",
        daily_calorie_target=2500,
        protein_target_g=150,
        carbs_target_g=300,
        fat_target_g=70,
    )

    captured_prompt = {}

    async def mock_post(url, **kwargs):
        captured_prompt["body"] = kwargs.get("json", {})
        return _make_gemini_response(json.dumps(VALID_SUGGESTIONS_JSON))

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.post = mock_post
        mock_client_cls.return_value = mock_client

        from backend.services.gemini_service import get_recommendations
        suggestions = await get_recommendations(meals, goals, hour=14)

    # Check remaining calorie/protein values appear in prompt
    user_prompt = captured_prompt["body"]["contents"][0]["parts"][0]["text"]
    assert "2150" in user_prompt  # 2500 - 350 remaining calories
    assert "138" in user_prompt   # 150 - 12 remaining protein
    assert len(suggestions) == 3


# ── Test 5: cache hit skips Gemini call ───────────────────────────────────────

@pytest.mark.asyncio
async def test_analyze_meal_cache_hit_skips_gemini():
    """When food_cache has a hit, Gemini should NOT be called."""
    cached_analysis = MealAnalysis(**VALID_ANALYSIS_JSON)

    with (
        patch("services.cache_service.get_cached_analysis", new_callable=AsyncMock, return_value=(cached_analysis, "grilled chicken breast")),
        patch("httpx.AsyncClient") as mock_client_cls,
    ):
        mock_client = AsyncMock()
        mock_client_cls.return_value = mock_client

        from backend.services.gemini_service import analyze_meal
        analysis, source = await analyze_meal("grilled chicken breast")

    # Gemini client was never instantiated for a real call
    mock_client.post.assert_not_called()
    assert source == "cache"
    assert analysis.food_name == "Grilled Chicken Breast"
