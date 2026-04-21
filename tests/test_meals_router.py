"""
tests/test_meals_router.py — Integration tests for meal endpoints.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest

os.environ.setdefault("GEMINI_API_KEY", "test-key")
os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("JWT_SECRET", "test-secret-for-testing-only-32-chars-long")
os.environ.setdefault("FIRESTORE_PROJECT_ID", "test-project")

from fastapi.testclient import TestClient
from backend.auth import create_jwt
from backend.main import app
from backend.models.meal import MealAnalysis, MealEntry

client = TestClient(app)


def _auth_headers(uid: str = "test-uid-123") -> dict:
    token = create_jwt(uid, f"{uid}@test.com", "Test User")
    return {"Authorization": f"Bearer {token}"}


MOCK_ANALYSIS = MealAnalysis(
    food_name="Oatmeal",
    calories=350,
    protein_g=12.0,
    carbs_g=55.0,
    fat_g=6.0,
    fiber_g=5.0,
    health_score=8,
    tip="Great breakfast.",
)

MOCK_ENTRY = MealEntry(
    id="meal-doc-id-1",
    user_id="test-uid-123",
    logged_at=datetime.now(timezone.utc),
    meal_type="breakfast",
    raw_input="oatmeal with berries",
    food_name="Oatmeal",
    calories=350,
    protein_g=12.0,
    carbs_g=55.0,
    fat_g=6.0,
    fiber_g=5.0,
    health_score=8,
    tip="Great breakfast.",
    source="gemini",
)


def test_post_meal_valid():
    with (
        patch("database.get_user_goals", new_callable=AsyncMock, return_value=None),
        patch("services.gemini_service.analyze_meal", new_callable=AsyncMock, return_value=(MOCK_ANALYSIS, "gemini")),
        patch("database.log_meal", new_callable=AsyncMock, return_value="meal-doc-id-1"),
    ):
        resp = client.post(
            "/meals",
            json={"raw_input": "oatmeal with berries", "meal_type": "breakfast"},
            headers=_auth_headers(),
        )
    assert resp.status_code == 201
    data = resp.json()
    assert data["food_name"] == "Oatmeal"
    assert data["id"] == "meal-doc-id-1"


def test_post_meal_empty_input_returns_422():
    resp = client.post(
        "/meals",
        json={"raw_input": "", "meal_type": "lunch"},
        headers=_auth_headers(),
    )
    assert resp.status_code == 422


def test_get_today_meals():
    with (
        patch("database.get_todays_meals", new_callable=AsyncMock, return_value=[MOCK_ENTRY]),
        patch("database.get_user_goals", new_callable=AsyncMock, return_value=None),
    ):
        resp = client.get("/meals/today", headers=_auth_headers())
    assert resp.status_code == 200
    body = resp.json()
    assert body["summary"]["total_calories"] == 350
    assert body["summary"]["meal_count"] == 1


def test_delete_meal_wrong_user_returns_403():
    other_meal = MOCK_ENTRY.model_copy(update={"user_id": "other-uid"})
    with patch("database.get_meal_by_id", new_callable=AsyncMock, return_value=other_meal):
        resp = client.delete(f"/meals/{other_meal.id}", headers=_auth_headers(uid="test-uid-123"))
    assert resp.status_code == 403


def test_get_today_no_auth_returns_401():
    resp = client.get("/meals/today")
    # HTTPBearer returns 403 when Authorization header is missing
    assert resp.status_code in (401, 403)
