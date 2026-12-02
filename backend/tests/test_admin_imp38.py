"""
Backend integration tests for IMP-38:
Admin CV Processing Monitoring, Diagnostics Instrumentation, Privacy-First & Safe Retry.
"""

import io
import os
import uuid
from unittest.mock import patch

from app.models.admin import AuditLog, SystemLog
from app.models.cv import CV, CVErrorCode
from app.models.profile import CandidateProfile
from app.services.admin_bootstrap_service import bootstrap_admin_account


def _login_headers(client, email: str, password: str):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json(), {"Authorization": f"Bearer {res.json()['access_token']}"}


def _create_admin_and_login(client, db_session, prefix="adm38"):
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "AdminPassword123!"
    user, _ = bootstrap_admin_account(
        db_session,
        email=email,
        password=pwd,
        full_name="IMP38 Admin",
        source="test",
    )
    tokens, headers = _login_headers(client, email, pwd)
    return user, tokens, headers


def _register_user_and_login(client, prefix="usr38"):
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "UserPassword123!"
    reg = client.post("/api/v1/auth/register", json={"email": email, "password": pwd})
    assert reg.status_code == 201, reg.text
    tokens, headers = _login_headers(client, email, pwd)
    return reg.json(), tokens, headers


def test_imp38_rbac_and_privacy_first_listing(client, db_session, tmp_path):
    """AC-1: Guest (401) & USER (403) blocked on all 3 endpoints; GET /admin/cvs NEVER exposes file_path or CV text."""
    _, _, admin_headers = _create_admin_and_login(client, db_session, prefix="rbac38")
    user_data, _, user_headers = _register_user_and_login(client, prefix="priv38")
    uid = uuid.UUID(user_data["id"])

    fake_cv_id = str(uuid.uuid4())
    for method, url, payload in [
        ("GET", "/api/v1/admin/cvs", None),
        ("POST", f"/api/v1/admin/cvs/{fake_cv_id}/retry", {"reason": "test"}),
        ("POST", "/api/v1/admin/cvs/retry-failed", {"limit": 10}),
    ]:
        assert client.request(method, url, json=payload).status_code == 401
        assert client.request(method, url, headers=user_headers, json=payload).status_code == 403

    secret_disk_path = str(tmp_path / "SECRET_SERVER_DIRECTORY_PATH" / "my_cv.pdf")
    cv = CV(
        user_id=uid,
        file_name="private_resume_38.pdf",
        file_path=secret_disk_path,
        file_type="pdf",
        file_size=4096,
        status="COMPLETED",
        processing_duration_ms=42,
    )
    db_session.add(cv)
    db_session.commit()

    res = client.get(
        f"/api/v1/admin/cvs?search=private_resume_38.pdf&file_type=pdf&status=COMPLETED",
        headers=admin_headers,
    )
    assert res.status_code == 200, res.text
    assert "SECRET_SERVER_DIRECTORY_PATH" not in res.text
    assert "file_path" not in res.text
    body = res.json()
    assert body["total_items"] == 1
    assert body["items"][0]["file_name"] == "private_resume_38.pdf"
    assert body["items"][0]["processing_duration_ms"] == 42
    assert body["summary"]["total"] >= 1


def test_imp38_upload_diagnostics_and_failed_capture(client, db_session):
    """AC-2: Successful upload records processing_duration_ms >= 1; parser failure saves FAILED, error_code, error_message & SystemLog."""
    _, _, admin_headers = _create_admin_and_login(client, db_session, prefix="diag38")
    _, _, user_headers = _register_user_and_login(client, prefix="upl38")

    # 1. Normal upload records processing_duration_ms >= 1 & COMPLETED
    ok_res = client.post(
        "/api/v1/cvs",
        headers=user_headers,
        files={"file": ("good_cv_38.pdf", io.BytesIO(b"%PDF-1.4 valid stub"), "application/pdf")},
        data={"update_profile": "false"},
    )
    assert ok_res.status_code == 202, ok_res.text
    ok_cv = db_session.query(CV).filter(CV.id == uuid.UUID(ok_res.json()["id"])).first()
    assert ok_cv.status == "COMPLETED"
    assert ok_cv.processing_duration_ms is not None and ok_cv.processing_duration_ms >= 1
    assert ok_cv.error_code is None

    # 2. Parser raising encrypted PDF error marks CV FAILED with PDF_ENCRYPTED + SystemLog
    with patch(
        "app.services.cv_service.PDFParser.parse",
        side_effect=RuntimeError("File is encrypted with password"),
    ):
        fail_res = client.post(
            "/api/v1/cvs",
            headers=user_headers,
            files={"file": ("locked_cv_38.pdf", io.BytesIO(b"%PDF-1.4 encrypted"), "application/pdf")},
            data={"update_profile": "false"},
        )
    assert fail_res.status_code == 202, fail_res.text
    fail_cv_id = uuid.UUID(fail_res.json()["id"])
    db_session.expire_all()
    fail_cv = db_session.query(CV).filter(CV.id == fail_cv_id).first()
    assert fail_cv.status == "FAILED"
    assert fail_cv.error_code == CVErrorCode.PDF_ENCRYPTED.value
    assert "encrypted" in (fail_cv.error_message or "").lower()
    assert fail_cv.processing_duration_ms is not None and fail_cv.processing_duration_ms >= 1

    # SystemLog recorded
    sys_log = (
        db_session.query(SystemLog)
        .filter(SystemLog.service == "cv_parser", SystemLog.message.ilike("%PDF_ENCRYPTED%"))
        .first()
    )
    assert sys_log is not None

    # Dashboard failed CV preview includes error_code & retry_count
    dash = client.get("/api/v1/admin/dashboard/overview?days=7", headers=admin_headers)
    assert dash.status_code == 200
    failed_previews = dash.json()["alerts"]["recent_failed_cvs"]
    matched_preview = next((c for c in failed_previews if c["id"] == str(fail_cv_id)), None)
    assert matched_preview is not None
    assert matched_preview["error_code"] == "PDF_ENCRYPTED"


def test_imp38_single_retry_profile_independence_missing_file_and_batch_retry(
    client, db_session, tmp_path
):
    """AC-3, AC-4, AC-5: Single retry succeeds without mutating CandidateProfile, missing file -> FILE_NOT_FOUND, COMPLETED -> 400, batch retry logs audit."""
    _, _, admin_headers = _create_admin_and_login(client, db_session, prefix="retry38")
    user_data, _, _ = _register_user_and_login(client, prefix="cand38")
    uid = uuid.UUID(user_data["id"])

    # Set a specific CandidateProfile snapshot to prove strict Profile Independence
    profile = db_session.query(CandidateProfile).filter(CandidateProfile.user_id == uid).first()
    profile.summary = "ORIGINAL_IMMUTABLE_SUMMARY_38"
    profile.target_roles = ["Backend Engineer"]
    profile.skills = [{"name": "Python", "category": "technical", "level": "senior"}]
    db_session.commit()

    # Create a real readable file on disk for CV 1 (FAILED with LLM_TIMEOUT -> will succeed on retry)
    good_file = tmp_path / "recoverable_38.pdf"
    good_file.write_bytes(b"%PDF-1.4 recoverable content")
    cv_recoverable = CV(
        user_id=uid,
        file_name="recoverable_38.pdf",
        file_path=str(good_file),
        file_type="pdf",
        file_size=good_file.stat().st_size,
        status="FAILED",
        error_code=CVErrorCode.LLM_TIMEOUT.value,
        error_message="Transient timeout",
        retry_count=0,
    )

    # CV 2 points to a deleted/missing file
    missing_path = str(tmp_path / "does_not_exist_38.pdf")
    cv_missing = CV(
        user_id=uid,
        file_name="missing_38.pdf",
        file_path=missing_path,
        file_type="pdf",
        file_size=1024,
        status="FAILED",
        error_code=CVErrorCode.CORRUPT_PDF.value,
        error_message="Previous error",
        retry_count=0,
    )

    # CV 3 & CV 4 for batch retry test
    batch_good_file = tmp_path / "batch_good_38.pdf"
    batch_good_file.write_bytes(b"%PDF-1.4 batch recoverable")
    cv_batch_ok = CV(
        user_id=uid,
        file_name="batch_good_38.pdf",
        file_path=str(batch_good_file),
        file_type="pdf",
        file_size=batch_good_file.stat().st_size,
        status="FAILED",
        error_code=CVErrorCode.LLM_TIMEOUT.value,
        error_message="Timeout 1",
        retry_count=0,
    )
    cv_batch_fail = CV(
        user_id=uid,
        file_name="batch_missing_38.pdf",
        file_path=str(tmp_path / "batch_gone_38.pdf"),
        file_type="pdf",
        file_size=512,
        status="FAILED",
        error_code=CVErrorCode.LLM_TIMEOUT.value,
        error_message="Timeout 2",
        retry_count=0,
    )

    db_session.add_all([cv_recoverable, cv_missing, cv_batch_ok, cv_batch_fail])
    db_session.commit()

    # 1. Single retry on recoverable CV -> COMPLETED, retry_count == 1, error cleared, Profile UNTOUCHED
    retry_ok = client.post(
        f"/api/v1/admin/cvs/{cv_recoverable.id}/retry",
        headers=admin_headers,
        json={"reason": "Khôi phục sau lỗi mạng"},
    )
    assert retry_ok.status_code == 200, retry_ok.text
    r_body = retry_ok.json()
    assert r_body["succeeded"] is True
    assert r_body["cv"]["status"] == "COMPLETED"
    assert r_body["cv"]["retry_count"] == 1
    assert r_body["cv"]["error_code"] is None
    assert r_body["cv"]["error_message"] is None

    db_session.expire_all()
    prof_after = db_session.query(CandidateProfile).filter(CandidateProfile.user_id == uid).first()
    assert prof_after.summary == "ORIGINAL_IMMUTABLE_SUMMARY_38"
    assert prof_after.target_roles == ["Backend Engineer"]
    assert prof_after.skills == [{"name": "Python", "category": "technical", "level": "senior"}]

    # 2. Retry already-COMPLETED CV -> 400 BadRequestError
    retry_completed = client.post(
        f"/api/v1/admin/cvs/{cv_recoverable.id}/retry",
        headers=admin_headers,
        json={},
    )
    assert retry_completed.status_code == 400

    # 3. Retry missing physical file -> remains FAILED with FILE_NOT_FOUND, retry_count == 1
    assert not os.path.exists(missing_path)
    retry_miss = client.post(
        f"/api/v1/admin/cvs/{cv_missing.id}/retry",
        headers=admin_headers,
        json={},
    )
    assert retry_miss.status_code == 200, retry_miss.text
    m_body = retry_miss.json()
    assert m_body["succeeded"] is False
    assert m_body["cv"]["status"] == "FAILED"
    assert m_body["cv"]["error_code"] == "FILE_NOT_FOUND"
    assert m_body["cv"]["retry_count"] == 1

    # 4. Batch retry filtered by error_code=LLM_TIMEOUT -> 1 succeeded, 1 still failed, AuditLog recorded
    batch_res = client.post(
        "/api/v1/admin/cvs/retry-failed",
        headers=admin_headers,
        json={"error_code": "LLM_TIMEOUT", "limit": 20, "reason": "Chạy lại lô timeout"},
    )
    assert batch_res.status_code == 200, batch_res.text
    b_body = batch_res.json()
    assert b_body["attempted_count"] >= 2
    assert b_body["succeeded_count"] >= 1
    assert b_body["still_failed_count"] >= 1

    single_audit = (
        db_session.query(AuditLog)
        .filter(AuditLog.action == "CV_RETRY_SINGLE", AuditLog.resource_id == str(cv_recoverable.id))
        .first()
    )
    batch_audit = db_session.query(AuditLog).filter(AuditLog.action == "CV_RETRY_BATCH").first()
    assert single_audit is not None
    assert batch_audit is not None
