"""
services/cache_service.py — Food cache read/write backed by Firestore.
Normalizes food names before lookup to maximize cache hit rate.
"""
from __future__ import annotations

import re

from models.meal import MealAnalysis
import database


def normalize_food_name(raw: str) -> str:
    """
    Normalize a food name for consistent cache key generation.
    Strips quantities, measurements, and extra whitespace.
    Examples:
      '2 cups of brown rice' → 'brown rice'
      '100g chicken breast'  → 'chicken breast'
    """
    # Remove leading numbers + units
    cleaned = re.sub(
        r"^\d+(\.\d+)?\s*(g|kg|ml|l|oz|lb|cup|cups|tbsp|tsp|slice|slices|piece|pieces|serving|servings)?\s*(of\s+)?",
        "",
        raw.lower().strip(),
        flags=re.IGNORECASE,
    )
    # Remove parenthetical notes like '(grilled)'
    cleaned = re.sub(r"\(.*?\)", "", cleaned)
    # Collapse whitespace
    cleaned = " ".join(cleaned.split())
    return cleaned[:100]  # cap at 100 chars for Firestore doc IDs


async def get_cached_analysis(raw_input: str) -> tuple[MealAnalysis | None, str]:
    """
    Look up the food in Firestore cache.
    Returns (analysis | None, normalized_key).
    """
    key = normalize_food_name(raw_input)
    analysis = await database.get_food_cache(key)
    return analysis, key


async def store_analysis(raw_input: str, analysis: MealAnalysis) -> None:
    """Store a fresh Gemini analysis in the food cache."""
    key = normalize_food_name(raw_input)
    await database.set_food_cache(key, analysis)
