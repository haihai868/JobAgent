import os
import uuid
from unittest.mock import patch
import pytest
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from app.api.deps import get_current_user_optional
from app.core.config import Settings, settings
from app.core.rate_limit import rate_limiter
from app.main import app
from app.models.user import User


def test_weak_secret_key_fails_fast_outside_testing():
    """Verify weak SECRET_KEY is allowed in development, but fails fast in production when TESTING != '1'."""
    with patch.dict(os.environ, {"TESTING": "0"}):
        # Allowed in development mode for local convenience
        dev_settings = Settings(_env_file=None, SECRET_KEY="secret-key", ENVIRONMENT="development", TESTING="0")
        assert dev_settings.SECRET_KEY == "secret-key"

        # Still strictly forbidden in production mode
        with pytest.raises(ValidationError):
            Settings(_env_file=None, SECRET_KEY="secret-key", ENVIRONMENT="production", TESTING="0")

        with pytest.raises(ValidationError):
            Settings(_env_file=None, SECRET_KEY="too-short-secret", ENVIRONMENT="production", TESTING="0")

        strong_settings = Settings(
            _env_file=None,
            SECRET_KEY="s" * 40,
            ENVIRONMENT="production",
            TESTING="0",
            CORS_ORIGINS="https://app.jobagent.vn, https://admin.jobagent.vn",
        )
        assert strong_settings.get_cors_origins() == [
            "https://app.jobagent.vn",
            "https://admin.jobagent.vn",
        ]


def test_email_normalization_and_password_72_byte_limit(client):
    """Verify email .lower() normalization and UTF-8 72-byte password boundary."""
    # > 72 ASCII bytes rejected cleanly with 422 (never 500)
    res_long_ascii = client.post(
        "/api/v1/auth/register",
        json={"email": "longpw@example.com", "password": "a" * 73},
    )
    assert res_long_ascii.status_code == 422

    # > 72 UTF-8 bytes (37 x 2-byte chars = 74 bytes) rejected cleanly with 422
    res_long_utf8 = client.post(
        "/api/v1/auth/register",
        json={"email": "utf8pw@example.com", "password": "á" * 37},
    )
    assert res_long_utf8.status_code == 422

    # Mixed-case & padded email normalized to lowercase; exact 72 bytes allowed
    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "  MixedCase.Security@Example.COM ",
            "password": "p" * 72,
            "full_name": "Security User",
        },
    )
    assert reg_res.status_code == 201
    assert reg_res.json()["email"] == "mixedcase.security@example.com"

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "MIXEDCASE.SECURITY@example.com", "password": "p" * 72},
    )
    assert login_res.status_code == 200
    assert "access_token" in login_res.json()


def test_inactive_user_blocked_403_and_optional_returns_none(client, db_session):
    """Verify deactivated users get 403 on auth endpoints and None in get_current_user_optional."""
    reg_res = client.post(
        "/api/v1/auth/register",
        json={"email": "inactive.check@example.com", "password": "Password123!"},
    )
    assert reg_res.status_code == 201

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "inactive.check@example.com", "password": "Password123!"},
    )
    assert login_res.status_code == 200
    tokens = login_res.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    # Deactivate user in DB
    user = db_session.query(User).filter(User.email == "inactive.check@example.com").first()
    user.is_active = False
    db_session.commit()

    # Optional dependency returns None for deactivated user
    assert get_current_user_optional(db=db_session, token=tokens["access_token"]) is None

    # Strict endpoints return 403
    me_res = client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 403

    login_again = client.post(
        "/api/v1/auth/login",
        json={"email": "inactive.check@example.com", "password": "Password123!"},
    )
    assert login_again.status_code == 403

    refresh_again = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh_again.status_code == 403


def test_refresh_token_rotation_and_replay_revocation(client):
    """Verify /auth/refresh rotates refresh tokens and revokes family on token replay."""
    client.post(
        "/api/v1/auth/register",
        json={"email": "rotate.user@example.com", "password": "Password123!"},
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "rotate.user@example.com", "password": "Password123!"},
    )
    assert login_res.status_code == 200
    refresh_1 = login_res.json()["refresh_token"]

    # First refresh rotates to refresh_2
    ref_res_1 = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert ref_res_1.status_code == 200
    refresh_2 = ref_res_1.json()["refresh_token"]
    assert refresh_2 != refresh_1

    # Replaying refresh_1 fails with 401 and revokes refresh_2 as well
    replay_res = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert replay_res.status_code == 401

    revoked_res = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})
    assert revoked_res.status_code == 401


def test_random_jobs_num_job_bounds(client):
    """Verify /jobs/random/{num_job} enforces 1 <= num_job <= 50."""
    assert client.get("/api/v1/jobs/random/0").status_code == 422
    assert client.get("/api/v1/jobs/random/-3").status_code == 422
    assert client.get("/api/v1/jobs/random/51").status_code == 422
    ok_res = client.get("/api/v1/jobs/random/5")
    assert ok_res.status_code == 200
    assert isinstance(ok_res.json(), list)


def test_cors_origins_configured_strictly():
    """Verify CORSMiddleware uses restricted origins from settings rather than wildcard '*'."""
    cors_mw = next((m for m in app.user_middleware if m.cls is CORSMiddleware), None)
    assert cors_mw is not None
    origins = cors_mw.kwargs.get("allow_origins", [])
    assert origins == settings.get_cors_origins()
    assert "*" not in origins


def test_rate_limiting_auth_and_chat(client):
    """Verify rate limiting returns 429 with Retry-After on /auth/* and /agent/chat."""
    rate_limiter.reset()
    email = f"ratelimit_{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/v1/auth/register", json={"email": email, "password": "Password123!", "full_name": "Rate Limit"})
    login_ok = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    assert login_ok.status_code == 200
    auth_headers = {"Authorization": f"Bearer {login_ok.json()['access_token']}"}
    rate_limiter.reset()

    try:
        with patch.dict(os.environ, {"TESTING": "0"}), \
             patch.object(settings, "RATE_LIMIT_ENABLED", True), \
             patch.object(settings, "RATE_LIMIT_AUTH_PER_MINUTE", 3), \
             patch.object(settings, "RATE_LIMIT_CHAT_PER_MINUTE", 2):
            for _ in range(3):
                res = client.post(
                    "/api/v1/auth/login",
                    json={"email": "nobody@example.com", "password": "wrongpassword"},
                )
                assert res.status_code == 401

            blocked_auth = client.post(
                "/api/v1/auth/login",
                json={"email": "nobody@example.com", "password": "wrongpassword"},
            )
            assert blocked_auth.status_code == 429
            assert "retry-after" in {k.lower() for k in blocked_auth.headers.keys()}

            with patch("app.api.v1.agent.is_llm_configured", return_value=False):
                for _ in range(2):
                    chat_ok = client.post(
                        "/api/v1/agent/chat",
                        headers=auth_headers,
                        json={"query": "/help"},
                    )
                    assert chat_ok.status_code == 200

                blocked_chat = client.post(
                    "/api/v1/agent/chat",
                    headers=auth_headers,
                    json={"query": "/help"},
                )
                assert blocked_chat.status_code == 429
                assert "retry-after" in {k.lower() for k in blocked_chat.headers.keys()}
    finally:
        rate_limiter.reset()
