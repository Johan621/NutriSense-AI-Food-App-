"""
tests/test_auth.py — Unit tests for JWT creation/verification and Google token verify.
"""
from __future__ import annotations

import time
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException
from jose import jwt

# Set env vars before importing config
import os
os.environ.setdefault("GEMINI_API_KEY", "test-key")
os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
os.environ.setdefault("JWT_SECRET", "test-secret-for-testing-only-32-chars-long")
os.environ.setdefault("FIRESTORE_PROJECT_ID", "test-project")


from backend.auth import create_jwt, decode_jwt, verify_google_token
from backend.config import settings


# ── Test 1: create_jwt + decode_jwt round-trip ────────────────────────────────

def test_jwt_round_trip():
    """create_jwt() + decode_jwt() should preserve user_id, email, and name."""
    token = create_jwt(
        user_id="uid-abc-123",
        email="test@example.com",
        display_name="Test User",
    )
    payload = decode_jwt(token)

    assert payload["sub"] == "uid-abc-123"
    assert payload["email"] == "test@example.com"
    assert payload["name"] == "Test User"


# ── Test 2: decode_jwt raises on expired token ────────────────────────────────

def test_decode_jwt_raises_on_expired():
    """decode_jwt() must raise HTTPException 401 for expired tokens."""
    from datetime import datetime, timedelta, timezone

    payload = {
        "sub": "uid-expired",
        "email": "expired@example.com",
        "name": "Expired User",
        "iat": datetime.now(timezone.utc) - timedelta(hours=2),
        "exp": datetime.now(timezone.utc) - timedelta(hours=1),  # already expired
    }
    expired_token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)

    with pytest.raises(HTTPException) as exc_info:
        decode_jwt(expired_token)

    assert exc_info.value.status_code == 401


# ── Test 3: decode_jwt raises on tampered token ───────────────────────────────

def test_decode_jwt_raises_on_tampered():
    """decode_jwt() must raise HTTPException 401 when signature is invalid."""
    token = create_jwt("uid-real", "real@example.com", "Real User")
    # Tamper with signature
    parts = token.split(".")
    tampered = parts[0] + "." + parts[1] + ".invalidsignatureXXXX"

    with pytest.raises(HTTPException) as exc_info:
        decode_jwt(tampered)

    assert exc_info.value.status_code == 401


# ── Test 4: verify_google_token raises on invalid credential ──────────────────

def test_verify_google_token_raises_on_invalid():
    """verify_google_token() raises HTTPException 401 for invalid credentials."""
    with patch("auth.id_token.verify_oauth2_token", side_effect=ValueError("bad token")):
        with pytest.raises(HTTPException) as exc_info:
            verify_google_token("invalid-credential-string")

    assert exc_info.value.status_code == 401
    assert "Invalid Google credential" in exc_info.value.detail
