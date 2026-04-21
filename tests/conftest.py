"""
tests/conftest.py — Shared pytest fixtures.
"""
import os
import pytest

# Set environment variables before any app imports
os.environ.setdefault("GEMINI_API_KEY", "test-gemini-key")
os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("JWT_SECRET", "test-secret-for-testing-only-32-chars-long!")
os.environ.setdefault("FIRESTORE_PROJECT_ID", "test-project-id")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379")
os.environ.setdefault("ENVIRONMENT", "test")
