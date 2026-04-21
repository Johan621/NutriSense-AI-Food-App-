"""
auth.py — Google Identity Services token verification + JWT issuance.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import structlog
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from jose import JWTError, jwt

from config import settings

logger = structlog.get_logger(__name__)
bearer_scheme = HTTPBearer()

# ── Google token verification ─────────────────────────────────────────────────

def verify_google_token(credential: str) -> dict:
    """
    Verify a Google Identity Services (GIS) ID token.
    Returns the decoded payload with 'sub', 'email', 'name', 'picture'.
    Raises HTTPException 401 on failure.
    """
    try:
        id_info = id_token.verify_oauth2_token(
            credential,
            google_requests.Request(),
            settings.google_client_id,
        )
        return id_info
    except ValueError as exc:
        logger.warning("google_token_invalid", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google credential",
        )


# ── JWT helpers ───────────────────────────────────────────────────────────────

def create_jwt(user_id: str, email: str, display_name: str) -> str:
    """Issue a short-lived JWT for the given user."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {
        "sub": user_id,
        "email": email,
        "name": display_name,
        "iat": now,
        "exp": expire,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_jwt(token: str) -> dict:
    """
    Decode and validate a JWT.
    Raises HTTPException 401 if invalid or expired.
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
        return payload
    except JWTError as exc:
        logger.warning("jwt_invalid", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )


# ── FastAPI dependency ─────────────────────────────────────────────────────────

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    """FastAPI dependency — returns decoded JWT payload for the current user."""
    return decode_jwt(credentials.credentials)
