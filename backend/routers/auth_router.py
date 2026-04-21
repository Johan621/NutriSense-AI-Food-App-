"""
routers/auth_router.py — Google OAuth2 sign-in + JWT refresh endpoints.
"""
from __future__ import annotations

import structlog
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

import database
from auth import create_jwt, verify_google_token

router = APIRouter(prefix="/auth", tags=["auth"])
logger = structlog.get_logger(__name__)


class GoogleAuthRequest(BaseModel):
    credential: str  # The GIS ID token from the frontend


class AuthResponse(BaseModel):
    token: str
    user_id: str
    email: str
    display_name: str
    photo_url: str | None


@router.post("/google", response_model=AuthResponse, status_code=status.HTTP_200_OK)
async def google_sign_in(body: GoogleAuthRequest) -> AuthResponse:
    """
    Verify a Google Identity Services credential, upsert the user in Firestore,
    and return a short-lived JWT.
    """
    payload = verify_google_token(body.credential)

    uid: str = payload["sub"]
    email: str = payload.get("email", "")
    display_name: str = payload.get("name", email.split("@")[0])
    photo_url: str | None = payload.get("picture")

    # Upsert user profile in Firestore
    await database.upsert_user(
        uid,
        {
            "uid": uid,
            "email": email,
            "display_name": display_name,
            "photo_url": photo_url,
        },
    )

    token = create_jwt(uid, email, display_name)
    logger.info("user_signed_in", uid=uid, email=email)

    return AuthResponse(
        token=token,
        user_id=uid,
        email=email,
        display_name=display_name,
        photo_url=photo_url,
    )


class RefreshRequest(BaseModel):
    token: str


@router.post("/refresh", response_model=AuthResponse, status_code=status.HTTP_200_OK)
async def refresh_token(body: RefreshRequest) -> AuthResponse:
    """
    Issue a new JWT given a still-valid (not-expired) existing token.
    This allows silent re-auth without forcing a Google prompt.
    """
    from auth import decode_jwt

    payload = decode_jwt(body.token)
    uid: str = payload["sub"]
    email: str = payload.get("email", "")
    display_name: str = payload.get("name", "")

    # Fetch latest photo_url from Firestore
    user = await database.get_user(uid)
    photo_url = user.photo_url if user else None

    new_token = create_jwt(uid, email, display_name)
    return AuthResponse(
        token=new_token,
        user_id=uid,
        email=email,
        display_name=display_name,
        photo_url=photo_url,
    )
@router.post("/dev-login", response_model=AuthResponse, status_code=status.HTTP_200_OK)
async def dev_login() -> AuthResponse:
    """
    Emergency development bypass. Generates a REAL JWT for a test account
    so the app can function fully without Google Auth.
    """
    uid = "dev_user_123"
    email = "dev@example.com"
    display_name = "Dev Tester"
    
    try:
        await database.upsert_user(
            uid,
            {
                "uid": uid,
                "email": email,
                "display_name": display_name,
                "photo_url": None,
            },
        )
        
        token = create_jwt(uid, email, display_name)
        return AuthResponse(
            token=token,
            user_id=uid,
            email=email,
            display_name=display_name,
            photo_url=None,
        )
    except Exception as exc:
        logger.error("dev_login_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Dev login failed: {str(exc)}"
        )
