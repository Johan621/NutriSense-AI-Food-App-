"""
config.py — NutriSense application settings via pydantic BaseSettings.
All values loaded from environment variables or .env file.
"""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── AI ──────────────────────────────────────────────────────────────────
    gemini_api_key: str
    gemini_model: str = "gemini-1.5-flash"

    # ── Auth ─────────────────────────────────────────────────────────────────
    google_client_id: str
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    # ── Cache ─────────────────────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379"

    # ── Database ──────────────────────────────────────────────────────────────
    firestore_project_id: str

    # ── App ───────────────────────────────────────────────────────────────────
    environment: str = "development"
    # Store as plain str to prevent pydantic-settings from JSON-decoding it
    # before our parser runs. The parsed list is exposed via the property below.
    allowed_origins_raw: str = "http://localhost:3000,http://localhost:8080"

    @property
    def allowed_origins(self) -> list[str]:
        """Return allowed origins parsed from comma-separated or JSON string."""
        import json
        raw = self.allowed_origins_raw.strip().strip("'\"")
        if raw.startswith("["):
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                pass
        # Support both comma and semicolon as separators
        # Also strip any accidental quotes passed from the terminal
        raw = raw.strip().strip('"').strip("'")
        if raw == "*":
            return ["*"]
        return [o.strip() for o in raw.replace(";", ",").split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


    @property
    def clean_gemini_api_key(self) -> str:
        return self.gemini_api_key.strip().strip("'\"")

settings = Settings()  # type: ignore[call-arg]
