"""
Comprehensive verification tests for IMP-35:
2-tier RBAC (USER/ADMIN), live DB revocation, anti-privilege-escalation,
AntiLockoutGuard, immutable AuditService with secret redaction,
SystemLogService + 5xx hook, hybrid SystemConfigService + secret masking,
and dual Admin bootstrap (CLI + env startup).
"""

import uuid
from fastapi.testclient import TestClient
import pytest

from app.core.config import settings
from app.core.exceptions import BadRequestError, ConflictError
from app.main import app
from app.models.admin import AuditLog, SystemConfig, SystemLog
from app.models.profile import CandidateProfile
from app.models.user import User, UserRole
from app.services.admin_bootstrap_service import (
    bootstrap_admin_account,
    bootstrap_initial_admin_from_env,
)
from app.services.admin_guards import AntiLockoutGuard
from app.services.audit_service import AuditService, sanitize_audit_payload
from app.services.system_config_service import SystemConfigService, mask_secret_value
from app.services.system_log_service import SystemLogService


def _register_and_login(client, email: str, password: str = "StrongPass123!", extra=None):
    payload = {"email": email, "password": password, "full_name": "Test User"}
    if extra:
        payload.update(extra)
    reg = client.post("/api/v1/auth/register", json=payload)
    assert reg.status_code == 201, reg.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    return reg.json(), {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_imp35_ac1_ac2_rbac_live_revocation_and_anti_escalation(client, db_session):
    """AC-1 & AC-2: Guest -> 401, USER -> 403, register ignores role=ADMIN, live demotion -> 403."""
    # 1. Guest blocked with 401
    guest_res = client.get("/api/v1/admin/health")
    assert guest_res.status_code == 401

    # 2. Attempting privilege escalation during registration still creates USER
    email = f"esc_{uuid.uuid4().hex[:8]}@example.com"
    user_data, headers = _register_and_login(client, email, extra={"role": "ADMIN"})
    assert user_data["role"] == "USER"

    me_res = client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["role"] == "USER"

    # 3. Standard USER blocked with 403
    user_admin_res = client.get("/api/v1/admin/health", headers=headers)
    assert user_admin_res.status_code == 403

    # 4. Promote user to ADMIN -> access granted immediately with same token
    db_user = db_session.query(User).filter(User.email == email).first()
    db_user.role = UserRole.ADMIN.value
    db_session.commit()

    ok_res = client.get("/api/v1/admin/health", headers=headers)
    assert ok_res.status_code == 200
    body = ok_res.json()
    assert body["status"] == "ok"
    assert body["role"] == "ADMIN"
    assert body["admin_email"] == email
    assert body["active_admin_count"] >= 1
    assert body["request_id"]
    assert ok_res.headers.get("X-Request-ID") == body["request_id"]

    # 5. Live DB demotion revokes admin access immediately on next request
    db_user.role = UserRole.USER.value
    db_session.commit()
    revoked_res = client.get("/api/v1/admin/health", headers=headers)
    assert revoked_res.status_code == 403


def test_imp35_ac3_anti_lockout_guard_invariants(db_session):
    """AC-3: Block self-lock (400), self-demote (400), and last-admin disable/demote (409)."""
    # Isolate active admin count inside this test safely
    prior_admins = (
        db_session.query(User)
        .filter(User.role == UserRole.ADMIN.value, User.is_active.is_(True))
        .all()
    )
    for a in prior_admins:
        a.role = UserRole.USER.value
    db_session.commit()

    admin_a, _ = bootstrap_admin_account(
        db_session,
        email=f"admin_a_{uuid.uuid4().hex[:8]}@example.com",
        password="AdminPassword123!",
        source="test",
    )
    other_actor = User(
        email=f"actor_{uuid.uuid4().hex[:8]}@example.com",
        password_hash="hashed",
        role=UserRole.USER.value,
        is_active=True,
    )
    db_session.add(other_actor)
    db_session.commit()

    try:
        # Self-lock -> 400
        with pytest.raises(BadRequestError):
            AntiLockoutGuard.assert_can_change_user_status(db_session, admin_a, admin_a, False)

        # Self-demote -> 400
        with pytest.raises(BadRequestError):
            AntiLockoutGuard.assert_can_change_user_role(db_session, admin_a, admin_a, "USER")

        # Invalid role -> 400
        with pytest.raises(BadRequestError):
            AntiLockoutGuard.assert_can_change_user_role(db_session, other_actor, admin_a, "SUPERUSER")

        # Last active admin cannot be disabled or demoted -> 409
        with pytest.raises(ConflictError):
            AntiLockoutGuard.assert_can_change_user_status(db_session, other_actor, admin_a, False)
        with pytest.raises(ConflictError):
            AntiLockoutGuard.assert_can_change_user_role(db_session, other_actor, admin_a, "USER")

        # Add second active admin -> admin_a may now disable or demote admin_b
        admin_b, _ = bootstrap_admin_account(
            db_session,
            email=f"admin_b_{uuid.uuid4().hex[:8]}@example.com",
            password="AdminPassword123!",
            source="test",
        )
        AntiLockoutGuard.assert_can_change_user_status(db_session, admin_a, admin_b, False)
        assert AntiLockoutGuard.assert_can_change_user_role(db_session, admin_a, admin_b, "USER") == "USER"
    finally:
        for a in prior_admins:
            a.role = UserRole.ADMIN.value
        db_session.commit()


def test_imp35_ac4_audit_service_redaction_and_atomic_rollback(db_session):
    """AC-4: AuditService redacts secrets recursively and rolls back atomically on failure."""
    admin, _ = bootstrap_admin_account(
        db_session,
        email=f"audit_adm_{uuid.uuid4().hex[:8]}@example.com",
        password="AdminPassword123!",
        source="test",
    )

    sanitized = sanitize_audit_payload(
        {
            "email": "u@example.com",
            "password": "plain-password",
            "nested": {
                "api_key": "sk-1234567890",
                "client_secret": "top-secret",
                "safe": "ok",
            },
            "headers": {"Authorization": "Bearer abc.def.ghi"},
        }
    )
    assert sanitized["email"] == "u@example.com"
    assert sanitized["password"] == "[REDACTED]"
    assert sanitized["nested"]["api_key"] == "[REDACTED]"
    assert sanitized["nested"]["client_secret"] == "[REDACTED]"
    assert sanitized["nested"]["safe"] == "ok"
    assert sanitized["headers"]["Authorization"] == "[REDACTED]"

    # Atomic rollback check: uncommitted AuditService.record vanishes on rollback
    rollback_action = f"ROLLBACK_TEST_{uuid.uuid4().hex[:6].upper()}"
    AuditService.record(
        db_session,
        admin_user_id=admin.id,
        action=rollback_action,
        resource_type="user",
        resource_id=str(admin.id),
        before_state={"password_hash": "hash123"},
        after_state={"role": "ADMIN"},
        ip_address="127.0.0.1",
        request_id="req-rollback-1",
        commit=False,
    )
    db_session.rollback()
    assert db_session.query(AuditLog).filter(AuditLog.action == rollback_action).first() is None

    # Committed record persists with redacted payload and no update/delete API on service
    commit_action = f"COMMIT_TEST_{uuid.uuid4().hex[:6].upper()}"
    entry = AuditService.record(
        db_session,
        admin_user_id=admin.id,
        action=commit_action,
        resource_type="user",
        resource_id=str(admin.id),
        before_state={"password_hash": "hash123", "role": "USER"},
        after_state={"role": "ADMIN"},
        ip_address="127.0.0.1",
        request_id="req-commit-1",
        commit=True,
    )
    assert entry.before_state["password_hash"] == "[REDACTED]"
    assert entry.before_state["role"] == "USER"
    assert not hasattr(AuditService, "update")
    assert not hasattr(AuditService, "delete")


def test_imp35_ac5_system_log_service_and_5xx_capture(db_session):
    """AC-5: SystemLogService isolates DB session & global 5xx handler logs errors with request_id."""
    req_id = f"req-{uuid.uuid4().hex[:10]}"
    logged = SystemLogService.log_error(
        service="cv_parser",
        message="Simulated parser error",
        context={"file": "bad.pdf", "Authorization": "Bearer secret-jwt"},
        request_id=req_id,
    )
    assert logged is not None
    fetched = db_session.query(SystemLog).filter(SystemLog.request_id == req_id).first()
    assert fetched is not None
    assert fetched.level == "ERROR"
    assert fetched.context["Authorization"] == "[REDACTED]"
    assert fetched.context["file"] == "bad.pdf"

    # Register temporary route raising an unhandled RuntimeError and verify 5xx capture
    boom_path = f"/_test_imp35_boom_{uuid.uuid4().hex[:6]}"

    @app.get(boom_path)
    def _boom_route():
        raise RuntimeError("Simulated unhandled crash for IMP-35")

    with TestClient(app, raise_server_exceptions=False) as safe_client:
        custom_rid = f"rid-{uuid.uuid4().hex[:8]}"
        resp = safe_client.get(boom_path, headers={"X-Request-ID": custom_rid})
        assert resp.status_code == 500
        body = resp.json()
        assert body["detail"] == "Internal server error."
        assert body["request_id"] == custom_rid
        assert "Traceback" not in resp.text

    db_session.expire_all()
    crash_log = db_session.query(SystemLog).filter(SystemLog.request_id == custom_rid).first()
    assert crash_log is not None
    assert crash_log.level == "ERROR"
    assert crash_log.service == "api"
    assert crash_log.context["path"] == boom_path
    assert crash_log.context["exception_type"] == "RuntimeError"


def test_imp35_ac6_system_config_hybrid_cache_and_secret_masking(db_session, monkeypatch):
    """AC-6: SystemConfigService overrides .env, invalidates cache, blocks secret keys, masks secrets."""
    SystemConfigService.invalidate_cache()
    db_session.query(SystemConfig).delete()
    db_session.commit()

    admin, _ = bootstrap_admin_account(
        db_session,
        email=f"cfg_adm_{uuid.uuid4().hex[:8]}@example.com",
        password="AdminPassword123!",
        source="test",
    )

    # 1. Default falls back to .env settings
    assert SystemConfigService.get_value(db_session, "cv.max_upload_size_mb") == settings.MAX_UPLOAD_SIZE_MB
    assert SystemConfigService.get_value(db_session, "llm.provider") == settings.LLM_PROVIDER

    # 2. Override value -> cache invalidated immediately & AuditLog recorded
    SystemConfigService.set_config(
        db_session,
        key="cv.max_upload_size_mb",
        value=25,
        actor=admin,
        ip_address="127.0.0.1",
        request_id="req-cfg-1",
    )
    assert SystemConfigService.get_value(db_session, "cv.max_upload_size_mb") == 25

    SystemConfigService.set_config(
        db_session,
        key="llm.provider",
        value="9router",
        actor=admin,
    )
    assert SystemConfigService.get_value(db_session, "llm.provider") == "9router"

    audit_row = (
        db_session.query(AuditLog)
        .filter(AuditLog.action == "SYSTEM_CONFIG_UPDATE", AuditLog.resource_id == "cv.max_upload_size_mb")
        .first()
    )
    assert audit_row is not None
    assert audit_row.after_state["value"] == 25

    # 3. Non-whitelisted secret keys and out-of-range values rejected
    with pytest.raises(BadRequestError):
        SystemConfigService.set_config(db_session, key="GEMINI_API_KEY", value="secret", actor=admin)
    with pytest.raises(BadRequestError):
        SystemConfigService.set_config(db_session, key="SECRET_KEY", value="secret", actor=admin)
    with pytest.raises(BadRequestError):
        SystemConfigService.set_config(db_session, key="cv.max_upload_size_mb", value=999, actor=admin)

    # 4. Secret masking never exposes raw API keys
    fake_secret = "AIzaSySuperSecretKeyValue9876"
    monkeypatch.setattr(settings, "GEMINI_API_KEY", fake_secret)
    assert mask_secret_value(fake_secret) == "***...9876"
    assert mask_secret_value("short") == "***"
    assert mask_secret_value("") is None

    statuses = SystemConfigService.get_masked_service_statuses()
    gemini_status = next(s for s in statuses if s["name"] == "GEMINI_API_KEY")
    assert gemini_status["is_configured"] is True
    assert gemini_status["preview"] == "***...9876"
    assert fake_secret not in str(statuses)

    # Clean up overrides so other tests see defaults
    db_session.query(SystemConfig).delete()
    db_session.commit()
    SystemConfigService.invalidate_cache()


def test_imp35_ac7_dual_bootstrap_idempotency_and_promote(db_session, monkeypatch):
    """AC-7: Bootstrap creates admin + CandidateProfile idempotently and promotes existing USER."""
    # 1. Create new admin + profile
    new_email = f"boot_new_{uuid.uuid4().hex[:8]}@example.com"
    u1, st1 = bootstrap_admin_account(
        db_session,
        email=new_email,
        password="AdminPassword123!",
        full_name="Root Admin",
        source="cli",
    )
    assert st1 == "created"
    assert u1.role == UserRole.ADMIN.value
    assert db_session.query(CandidateProfile).filter(CandidateProfile.user_id == u1.id).first() is not None

    # 2. Second call is idempotent
    u2, st2 = bootstrap_admin_account(
        db_session,
        email=new_email,
        password="DifferentPassword123!",
        source="cli",
    )
    assert st2 == "unchanged"
    assert u2.id == u1.id

    # 3. Promote existing USER via env bootstrap helper
    promo_email = f"boot_promo_{uuid.uuid4().hex[:8]}@example.com"
    existing_user = User(
        email=promo_email,
        password_hash="hashed",
        role=UserRole.USER.value,
        is_active=True,
    )
    db_session.add(existing_user)
    db_session.commit()

    monkeypatch.setattr(settings, "INITIAL_ADMIN_EMAIL", promo_email)
    monkeypatch.setattr(settings, "INITIAL_ADMIN_PASSWORD", "BootstrapPass123!")
    res = bootstrap_initial_admin_from_env(db_session)
    assert res is not None
    promoted, st3 = res
    assert st3 == "promoted"
    assert promoted.role == UserRole.ADMIN.value
    promo_audit = (
        db_session.query(AuditLog)
        .filter(AuditLog.action == "ADMIN_BOOTSTRAP_PROMOTE", AuditLog.resource_id == str(promoted.id))
        .first()
    )
    assert promo_audit is not None
    assert promo_audit.ip_address == "startup_bootstrap"
