"""
Backend integration tests for IMP-36:
Admin Dashboard Overview (UC-14 / FR-045) & Admin User Management (UC-15 / FR-046).
"""

import uuid

from app.models.admin import AuditLog
from app.models.chat_history import ConversationMessage, ConversationThread
from app.models.cv import CV
from app.models.job import Job
from app.models.profile import CandidateProfile
from app.models.saved_job import SavedJob
from app.models.taxonomy import TaxonomySkill
from app.models.user import User, UserRole
from app.services.admin_bootstrap_service import bootstrap_admin_account
from app.services.job_service import JobService
from app.services.system_log_service import SystemLogService
from app.services.taxonomy_service import TaxonomyService


def _login_headers(client, email: str, password: str):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json(), {"Authorization": f"Bearer {res.json()['access_token']}"}


def _create_admin_and_login(client, db_session, prefix="adm36"):
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "AdminPassword123!"
    user, _ = bootstrap_admin_account(
        db_session,
        email=email,
        password=pwd,
        full_name="IMP36 Admin",
        source="test",
    )
    tokens, headers = _login_headers(client, email, pwd)
    return user, tokens, headers


def _register_user_and_login(client, prefix="usr36", full_name="Candidate Demo"):
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "UserPassword123!"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": pwd, "full_name": full_name},
    )
    assert reg.status_code == 201, reg.text
    tokens, headers = _login_headers(client, email, pwd)
    return reg.json(), tokens, headers


def test_imp36_rbac_blocks_guest_and_standard_user(client, db_session):
    """AC-6: All 5 IMP-36 endpoints enforce 401 for Guest and 403 for standard USER."""
    user_data, _, user_headers = _register_user_and_login(client)
    uid = user_data["id"]

    endpoints = [
        ("GET", "/api/v1/admin/dashboard/overview"),
        ("GET", "/api/v1/admin/users"),
        ("GET", f"/api/v1/admin/users/{uid}"),
        ("PATCH", f"/api/v1/admin/users/{uid}/status"),
        ("PATCH", f"/api/v1/admin/users/{uid}/role"),
    ]
    for method, url in endpoints:
        payload = {"is_active": False} if url.endswith("/status") else ({"role": "ADMIN"} if url.endswith("/role") else None)
        g_res = client.request(method, url, json=payload)
        assert g_res.status_code == 401, f"Guest not 401 on {method} {url}: {g_res.status_code}"
        u_res = client.request(method, url, headers=user_headers, json=payload)
        assert u_res.status_code == 403, f"USER not 403 on {method} {url}: {u_res.status_code}"


def test_imp36_dashboard_overview_metrics_trends_and_alerts(client, db_session):
    """AC-1: Dashboard overview computes real metrics, 7/30-day contiguous trends, and alerts."""
    TaxonomyService.ensure_initialized(db_session)
    JobService._seed_initial_jobs_if_empty(db_session)
    admin, _, admin_headers = _create_admin_and_login(client, db_session, prefix="dash_adm")
    u_data, _, _ = _register_user_and_login(client, prefix="dash_usr")
    uid = uuid.UUID(u_data["id"])

    # Seed representative data across tables
    cv_ok = CV(
        user_id=uid,
        file_name="resume_ok.pdf",
        file_path="/tmp/resume_ok.pdf",
        file_type="pdf",
        file_size=102400,
        status="COMPLETED",
    )
    cv_fail = CV(
        user_id=uid,
        file_name="corrupt_cv.pdf",
        file_path="/tmp/corrupt_cv.pdf",
        file_type="pdf",
        file_size=51200,
        status="FAILED",
    )
    job_salaried = Job(
        source="Imp36Test",
        external_id=f"sal_{uuid.uuid4().hex[:6]}",
        title="Python Engineer",
        company="VN Tech",
        location="Hanoi",
        is_remote=True,
        salary_min=25_000_000,
        salary_max=40_000_000,
        salary_currency="VND",
        required_skills=["Python"],
        preferred_skills=[],
    )
    job_negotiable = Job(
        source="Imp36Test",
        external_id=f"neg_{uuid.uuid4().hex[:6]}",
        title="Platform Lead",
        company="Stealth Co",
        location="Ho Chi Minh City",
        is_remote=False,
        salary_min=None,
        salary_max=None,
        salary_currency="VND",
        required_skills=["Python"],
        preferred_skills=[],
    )
    thread = ConversationThread(
        thread_id=f"thr_{uuid.uuid4().hex[:8]}",
        user_id=uid,
        title="Test Thread",
    )
    ai_skill = TaxonomySkill(
        canonical_name=f"imp36skill_{uuid.uuid4().hex[:6]}",
        display_name="IMP36 AI Skill",
        source="AI_EXTRACTED",
    )
    db_session.add_all([cv_ok, cv_fail, job_salaried, job_negotiable, thread, ai_skill])
    db_session.flush()
    db_session.add(
        ConversationMessage(thread_ref_id=thread.id, role="user", content="Tìm việc Python")
    )
    db_session.commit()

    err_rid = f"rid-dash-{uuid.uuid4().hex[:6]}"
    SystemLogService.log_error(
        service="cv_parser",
        message="IMP36 dashboard error alert",
        request_id=err_rid,
    )

    # 7-day window
    res7 = client.get("/api/v1/admin/dashboard/overview?days=7", headers=admin_headers)
    assert res7.status_code == 200, res7.text
    data7 = res7.json()
    assert data7["window_days"] == 7
    assert len(data7["trends"]) == 7

    kpis = data7["kpis"]
    assert kpis["users"]["total_users"] >= 2
    assert kpis["users"]["admin_users"] >= 1
    assert kpis["cvs"]["total_cvs"] >= 2
    assert kpis["cvs"]["failed_cvs"] >= 1
    assert 0.0 <= kpis["cvs"]["completed_rate_pct"] <= 100.0
    assert kpis["jobs"]["total_jobs"] >= 2
    assert kpis["jobs"]["salaried_jobs"] >= 1
    assert kpis["jobs"]["negotiable_jobs"] >= 1
    assert kpis["jobs"]["hidden_jobs"] == 0
    assert kpis["jobs"]["expired_jobs"] == 0
    assert kpis["ai_activity"]["total_threads"] >= 1
    assert kpis["ai_activity"]["messages_in_window"] >= 1
    assert kpis["ai_activity"]["telemetry"]["enabled"] is True
    assert kpis["ai_activity"]["telemetry"]["total_tokens"] is not None

    alerts = data7["alerts"]
    assert alerts["pending_ai_skills_count"] >= 1
    assert any(e["request_id"] == err_rid for e in alerts["recent_system_errors"])
    assert any(c["file_name"] == "corrupt_cv.pdf" for c in alerts["recent_failed_cvs"])

    # 30-day window & invalid days validation
    res30 = client.get("/api/v1/admin/dashboard/overview?days=30", headers=admin_headers)
    assert res30.status_code == 200
    assert len(res30.json()["trends"]) == 30

    res_bad = client.get("/api/v1/admin/dashboard/overview?days=15", headers=admin_headers)
    assert res_bad.status_code == 422


def test_imp36_user_list_detail_privacy_status_revoke_role_and_antilockout(client, db_session):
    """AC-2..AC-5: Search/filter users, privacy-first detail + audit logs, lock revokes refresh token, AntiLockout 400/409."""
    TaxonomyService.ensure_initialized(db_session)
    JobService._seed_initial_jobs_if_empty(db_session)
    admin, _, admin_headers = _create_admin_and_login(client, db_session, prefix="usr_adm")
    target_data, target_tokens, target_headers = _register_user_and_login(
        client, prefix="usr_target", full_name="Tran Minh Duc"
    )
    target_id = uuid.UUID(target_data["id"])

    # Populate private profile/CV/chat data to confirm detail endpoint NEVER leaks sensitive contents
    profile = db_session.query(CandidateProfile).filter(CandidateProfile.user_id == target_id).first()
    profile.summary = "SECRET_PRIVATE_SUMMARY_TEXT"
    profile.skills = [{"name": "Python"}]
    job = Job(
        source="Imp36SaveTest",
        external_id=f"sv_{uuid.uuid4().hex[:6]}",
        title="Backend Engineer",
        company="SaveCo",
        required_skills=["Python"],
        preferred_skills=[],
    )
    db_session.add(job)
    db_session.flush()
    db_session.add(SavedJob(user_id=target_id, job_id=job.id))
    thr = ConversationThread(thread_id=f"p_thr_{uuid.uuid4().hex[:8]}", user_id=target_id, title="Private Chat")
    db_session.add(thr)
    db_session.flush()
    db_session.add(
        ConversationMessage(thread_ref_id=thr.id, role="user", content="SECRET_CHAT_MESSAGE_CONTENT")
    )
    db_session.commit()

    # 1. Search & filter user list
    list_res = client.get(
        f"/api/v1/admin/users?search={target_data['email']}&role=USER&is_active=true&sort_by=email&sort_order=asc",
        headers=admin_headers,
    )
    assert list_res.status_code == 200, list_res.text
    listed = list_res.json()
    assert listed["total_items"] == 1
    row = listed["items"][0]
    assert row["email"] == target_data["email"]
    assert row["saved_jobs_count"] == 1
    assert row["chat_threads_count"] == 1
    assert "password_hash" not in row

    # 2. Lock target user with optional reason -> revokes refresh tokens + logs AuditLog
    lock_res = client.patch(
        f"/api/v1/admin/users/{target_id}/status",
        headers=admin_headers,
        json={"is_active": False, "reason": "Kiểm tra an ninh định kỳ"},
    )
    assert lock_res.status_code == 200, lock_res.text
    lock_body = lock_res.json()
    assert lock_body["user"]["is_active"] is False
    assert lock_body["revoked_sessions_count"] >= 1

    # Access token & refresh token of locked user are both rejected immediately
    assert client.get("/api/v1/auth/me", headers=target_headers).status_code == 403
    ref_res = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": target_tokens["refresh_token"]},
    )
    assert ref_res.status_code in {401, 403}

    # 3. Unlock & promote target user to ADMIN
    unlock_res = client.patch(
        f"/api/v1/admin/users/{target_id}/status",
        headers=admin_headers,
        json={"is_active": True, "reason": "Đã xác minh"},
    )
    assert unlock_res.status_code == 200
    assert unlock_res.json()["user"]["is_active"] is True

    promote_res = client.patch(
        f"/api/v1/admin/users/{target_id}/role",
        headers=admin_headers,
        json={"role": "ADMIN", "reason": "Cấp quyền vận hành"},
    )
    assert promote_res.status_code == 200
    assert promote_res.json()["user"]["role"] == "ADMIN"

    # 4. Privacy-First Detail endpoint returns metadata + audit logs, ZERO private text
    detail_res = client.get(f"/api/v1/admin/users/{target_id}", headers=admin_headers)
    assert detail_res.status_code == 200, detail_res.text
    detail_text = detail_res.text
    assert "SECRET_PRIVATE_SUMMARY_TEXT" not in detail_text
    assert "SECRET_CHAT_MESSAGE_CONTENT" not in detail_text
    assert "password_hash" not in detail_text
    detail = detail_res.json()
    assert detail["metrics"]["saved_jobs_count"] == 1
    assert detail["metrics"]["chat_threads_count"] == 1
    assert detail["metrics"]["chat_messages_30d"] >= 1
    assert detail["metrics"]["has_profile_skills"] is True
    assert len(detail["recent_audit_logs"]) >= 3
    actions = {log["action"] for log in detail["recent_audit_logs"]}
    assert {"USER_STATUS_UPDATE", "USER_ROLE_UPDATE"}.issubset(actions)

    # 5. Anti-Lockout via HTTP: Admin cannot self-lock (400) or self-demote (400)
    self_lock = client.patch(
        f"/api/v1/admin/users/{admin.id}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert self_lock.status_code == 400

    self_demote = client.patch(
        f"/api/v1/admin/users/{admin.id}/role",
        headers=admin_headers,
        json={"role": "USER"},
    )
    assert self_demote.status_code == 400

    # Demote target back to USER succeeds because admin is still active
    demote_res = client.patch(
        f"/api/v1/admin/users/{target_id}/role",
        headers=admin_headers,
        json={"role": "USER"},
    )
    assert demote_res.status_code == 200
    assert demote_res.json()["user"]["role"] == "USER"

    # Unknown user returns 404
    assert client.get(f"/api/v1/admin/users/{uuid.uuid4()}", headers=admin_headers).status_code == 404
