"""
models/user.py — Pydantic v2 models for user profiles and nutrition goals.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class UserProfile(BaseModel):
    uid: str
    email: str
    display_name: str
    photo_url: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_active: datetime = Field(default_factory=datetime.utcnow)


class UserGoal(BaseModel):
    goal_type: Literal[
        "lose_weight", "build_muscle", "maintain", "eat_healthier"
    ] = "maintain"
    dietary_restriction: Literal[
        "none", "vegetarian", "vegan", "gluten_free", "other"
    ] = "none"
    daily_calorie_target: int = Field(default=2000, ge=800, le=6000)
    protein_target_g: int = Field(default=100, ge=20, le=400)
    carbs_target_g: int = Field(default=250, ge=50, le=700)
    fat_target_g: int = Field(default=65, ge=20, le=300)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class UserGoalUpdate(BaseModel):
    """Request body for updating user goals — all fields optional."""
    goal_type: Literal[
        "lose_weight", "build_muscle", "maintain", "eat_healthier"
    ] | None = None
    dietary_restriction: Literal[
        "none", "vegetarian", "vegan", "gluten_free", "other"
    ] | None = None
    daily_calorie_target: int | None = Field(default=None, ge=800, le=6000)
    protein_target_g: int | None = Field(default=None, ge=20, le=400)
    carbs_target_g: int | None = Field(default=None, ge=50, le=700)
    fat_target_g: int | None = Field(default=None, ge=20, le=300)
