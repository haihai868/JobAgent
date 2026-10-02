import io
import pytest


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_auth_and_profile_flow(client):
    # 1. Register new user
    register_payload = {
        "email": "testuser@example.com",
        "password": "Password123!",
        "full_name": "Test User"
    }
    reg_res = client.post("/api/v1/auth/register", json=register_payload)
    assert reg_res.status_code == 201
    user_data = reg_res.json()
    assert user_data["email"] == "testuser@example.com"
    assert "id" in user_data

    # 2. Login
    login_payload = {
        "email": "testuser@example.com",
        "password": "Password123!"
    }
    login_res = client.post("/api/v1/auth/login", json=login_payload)
    assert login_res.status_code == 200
    token_data = login_res.json()
    assert "access_token" in token_data
    access_token = token_data["access_token"]
    headers = {"Authorization": f"Bearer {access_token}"}

    # 3. View current user info (/me)
    me_res = client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "testuser@example.com"

    # 4. Verify empty Profile was automatically initialized (1-1 independent)
    prof_res = client.get("/api/v1/candidate-profile", headers=headers)
    assert prof_res.status_code == 200
    profile_data = prof_res.json()
    assert profile_data["user_id"] == user_data["id"]
    assert profile_data["target_roles"] == []

    # 5. Manually update Profile
    update_payload = {
        "summary": "Junior Python Developer passionate about backend and microservices",
        "target_roles": ["Python Developer", "Backend Engineer"],
        "skills": [
            {"name": "Python", "category": "technical", "level": "intermediate"},
            {"name": "FastAPI", "category": "technical", "level": "junior"}
        ]
    }
    update_res = client.put("/api/v1/candidate-profile", json=update_payload, headers=headers)
    assert update_res.status_code == 200
    updated_profile = update_res.json()
    assert updated_profile["summary"] == update_payload["summary"]
    assert updated_profile["target_roles"] == ["Python Developer", "Backend Engineer"]
    assert len(updated_profile["skills"]) == 2


def test_cv_multi_upload_and_delete_independence(client):
    # Authenticate to obtain token
    login_res = client.post("/api/v1/auth/login", json={
        "email": "testuser@example.com",
        "password": "Password123!"
    })
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # 1. Upload first CV (without profile update)
    file_content_1 = b"%PDF-1.4 dummy pdf content for testing CV 1"
    cv1_res = client.post(
        "/api/v1/cvs",
        files={"file": ("Resume_Python.pdf", io.BytesIO(file_content_1), "application/pdf")},
        data={"update_profile": "false"},
        headers=headers
    )
    assert cv1_res.status_code == 202
    cv1_data = cv1_res.json()
    assert cv1_data["update_profile_requested"] is False
    cv1_id = cv1_data["id"]

    # 2. Upload second CV (multiple CVs for 1 user, with update_profile option)
    file_content_2 = b"%PDF-1.4 dummy pdf content for testing CV 2"
    cv2_res = client.post(
        "/api/v1/cvs",
        files={"file": ("Resume_Fullstack.pdf", io.BytesIO(file_content_2), "application/pdf")},
        data={"update_profile": "true"},
        headers=headers
    )
    assert cv2_res.status_code == 202
    cv2_data = cv2_res.json()
    assert cv2_data["update_profile_requested"] is True
    cv2_id = cv2_data["id"]

    # 3. Retrieve CV list (must include both CVs)
    list_res = client.get("/api/v1/cvs", headers=headers)
    assert list_res.status_code == 200
    cv_list = list_res.json()
    assert len(cv_list) >= 2
    uploaded_ids = [c["id"] for c in cv_list]
    assert cv1_id in uploaded_ids
    assert cv2_id in uploaded_ids

    # 4. Delete first CV
    del_res = client.delete(f"/api/v1/cvs/{cv1_id}", headers=headers)
    assert del_res.status_code == 200
    assert "Candidate Profile remains untouched" in del_res.json()["message"]

    # 5. Verify CandidateProfile remains intact after CV deletion!
    prof_res = client.get("/api/v1/candidate-profile", headers=headers)
    assert prof_res.status_code == 200
    assert prof_res.json()["summary"] == "Junior Python Developer passionate about backend and microservices"


def test_job_search_and_saved_jobs_flow(client):
    # Authenticate to obtain token
    login_res = client.post("/api/v1/auth/login", json={
        "email": "testuser@example.com",
        "password": "Password123!"
    })
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # 1. Search jobs by keyword and location
    search_payload = {
        "target_role": "Python",
        "location": "Hanoi",
        "page": 1,
        "page_size": 10
    }
    search_res = client.post("/api/v1/jobs/search", json=search_payload, headers=headers)
    assert search_res.status_code == 200
    search_data = search_res.json()
    assert "items" in search_data
    assert search_data["total_items"] >= 1
    first_job = search_data["items"][0]
    job_id = first_job["id"]
    assert first_job["is_saved"] is False

    # 2. Search jobs using criteria from CandidateProfile (use_candidate_profile = true)
    prof_search_res = client.post("/api/v1/jobs/search", json={"use_candidate_profile": True}, headers=headers)
    assert prof_search_res.status_code == 200
    assert len(prof_search_res.json()["items"]) >= 1

    # 3. Retrieve job detail
    detail_res = client.get(f"/api/v1/jobs/{job_id}", headers=headers)
    assert detail_res.status_code == 200
    assert detail_res.json()["id"] == job_id
    assert detail_res.json()["is_saved"] is False

    # 4. Save job (Saved Jobs - MVP Core)
    save_res = client.post(f"/api/v1/saved-jobs/{job_id}", headers=headers)
    assert save_res.status_code == 201
    assert save_res.json()["job_id"] == job_id

    # 5. Re-save to test idempotence / duplicate prevention
    save_dup_res = client.post(f"/api/v1/saved-jobs/{job_id}", headers=headers)
    assert save_dup_res.status_code == 201
    assert "already in your saved list" in save_dup_res.json()["message"]

    # 6. Retrieve saved jobs list
    saved_list_res = client.get("/api/v1/saved-jobs", headers=headers)
    assert saved_list_res.status_code == 200
    saved_data = saved_list_res.json()
    assert saved_data["total_items"] >= 1
    assert saved_data["items"][0]["job"]["id"] == job_id

    # 7. Check that job search/detail reflects is_saved == True
    detail_check = client.get(f"/api/v1/jobs/{job_id}", headers=headers)
    assert detail_check.json()["is_saved"] is True

    # 8. Unsave job
    unsave_res = client.delete(f"/api/v1/saved-jobs/{job_id}", headers=headers)
    assert unsave_res.status_code == 200

    # 9. Verify saved jobs list is now empty
    saved_list_after = client.get("/api/v1/saved-jobs", headers=headers)
    assert saved_list_after.json()["total_items"] == 0
