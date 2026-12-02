"""
Backend integration tests for IMP-37:
Admin Job Lifecycle, Salary Moderation, Bulk Import (JSON/CSV), and Atomic Deduplication Merge.
"""

import uuid
from datetime import datetime, timedelta, timezone

from app.models.admin import AuditLog
from app.models.job import Job, JobStatus
from app.models.saved_job import SavedJob
from app.services.admin_bootstrap_service import bootstrap_admin_account
from app.services.job_service import JobService
from app.services.taxonomy_service import TaxonomyService


def _login_headers(client, email: str, password: str):
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json(), {"Authorization": f"Bearer {res.json()['access_token']}"}


def _create_admin_and_login(client, db_session, prefix="adm37"):
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "AdminPassword123!"
    user, _ = bootstrap_admin_account(
        db_session,
        email=email,
        password=pwd,
        full_name="IMP37 Admin",
        source="test",
    )
    tokens, headers = _login_headers(client, email, pwd)
    return user, tokens, headers


def _register_user_and_login(client, prefix="usr37"):
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "UserPassword123!"
    reg = client.post("/api/v1/auth/register", json={"email": email, "password": pwd})
    assert reg.status_code == 201, reg.text
    tokens, headers = _login_headers(client, email, pwd)
    return reg.json(), tokens, headers


def test_imp37_rbac_blocks_guest_and_standard_user(client, db_session):
    """AC-1: Guest (401) and standard USER (403) are blocked on all 9 /api/v1/admin/jobs endpoints."""
    _, _, user_headers = _register_user_and_login(client, prefix="rbac37")
    fake_id = str(uuid.uuid4())

    cases = [
        ("GET", "/api/v1/admin/jobs", None),
        ("POST", "/api/v1/admin/jobs", {"title": "X", "company": "Y"}),
        ("PUT", f"/api/v1/admin/jobs/{fake_id}", {"title": "X", "company": "Y"}),
        ("PATCH", f"/api/v1/admin/jobs/{fake_id}/status", {"status": "HIDDEN"}),
        ("DELETE", f"/api/v1/admin/jobs/{fake_id}", None),
        ("POST", "/api/v1/admin/jobs/expire-overdue", None),
        ("POST", "/api/v1/admin/jobs/bulk-import", {"items": []}),
        ("GET", "/api/v1/admin/jobs/duplicates", None),
        ("POST", "/api/v1/admin/jobs/merge-duplicates", {"primary_job_id": fake_id, "duplicate_job_ids": [str(uuid.uuid4())]}),
    ]
    for method, url, payload in cases:
        g_res = client.request(method, url, json=payload)
        assert g_res.status_code == 401, f"Guest not 401 on {method} {url}: {g_res.status_code}"
        u_res = client.request(method, url, headers=user_headers, json=payload)
        assert u_res.status_code == 403, f"USER not 403 on {method} {url}: {u_res.status_code}"


def test_imp37_crud_salary_validation_lifecycle_isolation_and_dashboard(client, db_session):
    """AC-1 & AC-2: Salary validation 422, CRUD + taxonomy + audit, hidden/expired jobs vanish from candidate search & update dashboard."""
    TaxonomyService.ensure_initialized(db_session)
    JobService._seed_initial_jobs_if_empty(db_session)
    _, _, admin_headers = _create_admin_and_login(client, db_session, prefix="crud37")
    _, _, user_headers = _register_user_and_login(client, prefix="cand37")

    # 1. Invalid salary_min > salary_max -> 422
    bad_sal = client.post(
        "/api/v1/admin/jobs",
        headers=admin_headers,
        json={
            "title": "Invalid Salary Role",
            "company": "BadCo",
            "salary_min": 50_000_000,
            "salary_max": 30_000_000,
            "salary_currency": "VND",
        },
    )
    assert bad_sal.status_code == 422

    # 2. Create valid job with salary + expires_at + skills -> computes taxonomy & canonical_hash + AuditLog
    unique_marker = f"IMP37UniqueRole_{uuid.uuid4().hex[:6]}"
    future_expiry = (datetime.now(timezone.utc) + timedelta(days=14)).replace(microsecond=0)
    create_res = client.post(
        "/api/v1/admin/jobs",
        headers=admin_headers,
        json={
            "title": f"Senior Python Backend {unique_marker}",
            "company": "Nebula Labs",
            "location": "Hà Nội",
            "is_remote": True,
            "salary_min": 30_000_000,
            "salary_max": 45_000_000,
            "salary_currency": "vnd",
            "required_skills": ["Python", "FastAPI", "PostgreSQL"],
            "preferred_skills": ["Docker"],
            "source": "Admin",
            "expires_at": future_expiry.isoformat(),
        },
    )
    assert create_res.status_code == 201, create_res.text
    created = create_res.json()
    job_id = created["id"]
    assert created["salary_currency"] == "VND"
    assert created["salary_range"] == "30 - 45 triệu VND"
    assert created["status"] == "ACTIVE"
    assert created["expires_at"] is not None
    assert created["canonical_hash"] and len(created["canonical_hash"]) == 64
    assert len(created["canonical_skills"]) >= 1

    # Candidate search & detail return expires_at when ACTIVE
    cand_search_1 = client.post(
        "/api/v1/jobs/search",
        headers=user_headers,
        json={"query": unique_marker, "search_mode": "db"},
    )
    assert cand_search_1.status_code == 200
    matched_item = next((j for j in cand_search_1.json()["items"] if j["id"] == job_id), None)
    assert matched_item is not None
    assert matched_item["expires_at"] is not None

    cand_detail = client.get(f"/api/v1/jobs/{job_id}", headers=user_headers)
    assert cand_detail.status_code == 200
    assert cand_detail.json()["expires_at"] is not None

    # 3. Admin hides job -> immediately disappears from candidate search & random, dashboard hidden_jobs >= 1
    hide_res = client.patch(
        f"/api/v1/admin/jobs/{job_id}/status",
        headers=admin_headers,
        json={"status": "HIDDEN", "reason": "Tạm ẩn kiểm duyệt lương"},
    )
    assert hide_res.status_code == 200
    assert hide_res.json()["status"] == "HIDDEN"

    cand_search_2 = client.post(
        "/api/v1/jobs/search",
        headers=user_headers,
        json={"query": unique_marker, "search_mode": "db"},
    )
    assert cand_search_2.status_code == 200
    assert not any(j["id"] == job_id for j in cand_search_2.json()["items"])

    rand_res = client.get("/api/v1/jobs/random/50")
    assert rand_res.status_code == 200
    assert not any(j["id"] == job_id for j in rand_res.json())

    dash = client.get("/api/v1/admin/dashboard/overview?days=7", headers=admin_headers)
    assert dash.status_code == 200
    assert dash.json()["kpis"]["jobs"]["hidden_jobs"] >= 1

    # 4. Update job (PUT) -> updates salary & restores ACTIVE
    upd_res = client.put(
        f"/api/v1/admin/jobs/{job_id}",
        headers=admin_headers,
        json={
            "title": f"Lead Python Backend {unique_marker}",
            "company": "Nebula Labs",
            "location": "Hà Nội",
            "is_remote": True,
            "salary_min": 2500,
            "salary_max": 3500,
            "salary_currency": "USD",
            "required_skills": ["Python", "FastAPI"],
            "source": "Admin",
            "status": "ACTIVE",
        },
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["salary_range"] == "$2,500 - $3,500"
    assert upd_res.json()["status"] == "ACTIVE"

    # 5. List jobs with filters
    list_res = client.get(
        f"/api/v1/admin/jobs?search={unique_marker}&salary_currency=USD&has_salary=true&status=ACTIVE",
        headers=admin_headers,
    )
    assert list_res.status_code == 200
    assert list_res.json()["total_items"] == 1

    # 6. Delete job -> records JOB_DELETE audit log
    del_res = client.delete(f"/api/v1/admin/jobs/{job_id}", headers=admin_headers)
    assert del_res.status_code == 200
    assert del_res.json()["deleted_job_id"] == job_id

    actions = {
        row[0]
        for row in db_session.query(AuditLog.action).filter(AuditLog.resource_id == job_id).all()
    }
    assert {"JOB_CREATE", "JOB_STATUS_UPDATE", "JOB_UPDATE", "JOB_DELETE"}.issubset(actions)


def test_imp37_expire_overdue_and_bulk_import_json_csv(client, db_session):
    """AC-3 & AC-4: Overdue sweep expires only past-due ACTIVE jobs; bulk import JSON & CSV handles skip/update/errors."""
    TaxonomyService.ensure_initialized(db_session)
    JobService._seed_initial_jobs_if_empty(db_session)
    _, _, admin_headers = _create_admin_and_login(client, db_session, prefix="bulk37")

    now = datetime.now(timezone.utc)
    past_job = client.post(
        "/api/v1/admin/jobs",
        headers=admin_headers,
        json={
            "title": f"Overdue Job {uuid.uuid4().hex[:6]}",
            "company": "ClockCo",
            "expires_at": (now - timedelta(days=2)).isoformat(),
            "status": "ACTIVE",
        },
    ).json()
    future_job = client.post(
        "/api/v1/admin/jobs",
        headers=admin_headers,
        json={
            "title": f"Future Job {uuid.uuid4().hex[:6]}",
            "company": "ClockCo",
            "expires_at": (now + timedelta(days=10)).isoformat(),
            "status": "ACTIVE",
        },
    ).json()

    sweep = client.post("/api/v1/admin/jobs/expire-overdue", headers=admin_headers)
    assert sweep.status_code == 200, sweep.text
    sweep_body = sweep.json()
    assert past_job["id"] in sweep_body["expired_job_ids"]
    assert future_job["id"] not in sweep_body["expired_job_ids"]

    # JSON bulk import: 1 valid + 1 invalid salary + 1 duplicate of first
    tag = uuid.uuid4().hex[:6]
    json_import = client.post(
        "/api/v1/admin/jobs/bulk-import",
        headers=admin_headers,
        json={
            "on_duplicate": "skip",
            "items": [
                {
                    "title": f"Data Engineer {tag}",
                    "company": "DataVN",
                    "location": "Hanoi",
                    "salary_min": 25_000_000,
                    "salary_max": 35_000_000,
                    "salary_currency": "VND",
                    "required_skills": ["Python", "SQL"],
                },
                {
                    "title": f"Broken Salary {tag}",
                    "company": "DataVN",
                    "salary_min": 50_000_000,
                    "salary_max": 10_000_000,
                    "salary_currency": "VND",
                },
                {
                    "title": f"Data Engineer {tag}",
                    "company": "DataVN",
                    "location": "Hanoi",
                    "salary_min": 30_000_000,
                    "salary_max": 45_000_000,
                },
            ],
        },
    )
    assert json_import.status_code == 200, json_import.text
    jr = json_import.json()
    assert jr["total_rows"] == 3
    assert jr["created_count"] == 1
    assert jr["skipped_count"] == 1
    assert len(jr["errors"]) == 1
    assert jr["errors"][0]["row_index"] == 2

    # CSV bulk import with on_duplicate="update" updates the existing job and creates 1 new
    csv_text = (
        "title,company,location,is_remote,salary_min,salary_max,salary_currency,required_skills\n"
        f"Data Engineer {tag},DataVN,Hanoi,true,32000000,48000000,VND,Python;SQL;Spark\n"
        f"DevOps Engineer {tag},CloudVN,Da Nang,false,2000,3000,USD,Docker;Kubernetes\n"
    )
    csv_import = client.post(
        "/api/v1/admin/jobs/bulk-import",
        headers=admin_headers,
        json={"csv_content": csv_text, "on_duplicate": "update"},
    )
    assert csv_import.status_code == 200, csv_import.text
    cr = csv_import.json()
    assert cr["total_rows"] == 2
    assert cr["updated_count"] == 1
    assert cr["created_count"] == 1
    assert cr["errors"] == []


def test_imp37_duplicate_detection_and_atomic_saved_job_merge(client, db_session):
    """AC-5: Detect duplicate cluster and merge safely when User A saved duplicate & User B saved both."""
    TaxonomyService.ensure_initialized(db_session)
    JobService._seed_initial_jobs_if_empty(db_session)
    _, _, admin_headers = _create_admin_and_login(client, db_session, prefix="dup37")
    user_a, _, _ = _register_user_and_login(client, prefix="dupa37")
    user_b, _, _ = _register_user_and_login(client, prefix="dupb37")
    uid_a = uuid.UUID(user_a["id"])
    uid_b = uuid.UUID(user_b["id"])

    tag = uuid.uuid4().hex[:6]
    # Insert 2 duplicate jobs with identical title/company/location (different Unicode spacing/case)
    j1 = Job(
        source="SourceA",
        title=f"Fullstack React Developer {tag}",
        company="MegaTech Vietnam",
        location="Hà Nội",
        salary_min=25_000_000,
        salary_max=38_000_000,
        salary_currency="VND",
        required_skills=["React", "TypeScript", "Node.js"],
        preferred_skills=[],
        description="Full detailed job description for primary record.",
    )
    j2 = Job(
        source="SourceB",
        title=f"fullstack react developer {tag}",
        company="MegaTech Vietnam",
        location="Ha Noi",
        required_skills=["React"],
        preferred_skills=[],
        description="Short copy",
    )
    db_session.add_all([j1, j2])
    db_session.flush()

    # User A only saved duplicate j2; User B saved BOTH j1 and j2
    db_session.add_all(
        [
            SavedJob(user_id=uid_a, job_id=j2.id),
            SavedJob(user_id=uid_b, job_id=j1.id),
            SavedJob(user_id=uid_b, job_id=j2.id),
        ]
    )
    db_session.commit()

    # 1. GET /duplicates detects the cluster (and backfills NULL canonical_hash)
    dup_res = client.get("/api/v1/admin/jobs/duplicates", headers=admin_headers)
    assert dup_res.status_code == 200, dup_res.text
    groups = dup_res.json()["groups"]
    target_group = next(
        (g for g in groups if {m["id"] for m in g["jobs"]} >= {str(j1.id), str(j2.id)}),
        None,
    )
    assert target_group is not None

    # 2. Invalid merge (primary inside duplicate_job_ids) -> 400
    bad_merge = client.post(
        "/api/v1/admin/jobs/merge-duplicates",
        headers=admin_headers,
        json={"primary_job_id": str(j1.id), "duplicate_job_ids": [str(j1.id), str(j2.id)]},
    )
    assert bad_merge.status_code == 400

    # 3. Valid atomic merge j2 -> j1
    merge_res = client.post(
        "/api/v1/admin/jobs/merge-duplicates",
        headers=admin_headers,
        json={
            "primary_job_id": str(j1.id),
            "duplicate_job_ids": [str(j2.id)],
            "reason": "Gộp tin trùng nguồn",
        },
    )
    assert merge_res.status_code == 200, merge_res.text
    mb = merge_res.json()
    assert mb["merged_count"] == 1
    assert mb["migrated_saved_jobs"] == 1
    assert mb["deduplicated_saved_jobs"] == 1

    # Verify both User A and User B have exactly 1 SavedJob pointing to j1, and 0 pointing to j2
    db_session.expire_all()
    saved_a = db_session.query(SavedJob).filter(SavedJob.user_id == uid_a).all()
    saved_b = db_session.query(SavedJob).filter(SavedJob.user_id == uid_b).all()
    assert [s.job_id for s in saved_a] == [j1.id]
    assert [s.job_id for s in saved_b] == [j1.id]

    refreshed_j2 = db_session.query(Job).filter(Job.id == j2.id).first()
    assert refreshed_j2.status == JobStatus.DUPLICATE.value
    assert refreshed_j2.duplicate_of_id == j1.id

    audit = (
        db_session.query(AuditLog)
        .filter(AuditLog.action == "JOB_MERGE_DUPLICATES", AuditLog.resource_id == str(j1.id))
        .first()
    )
    assert audit is not None
