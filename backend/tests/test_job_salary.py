"""
Unit and API tests for Job salary fields, strict-currency filtering,
web salary extraction, and agent tool/picker serialization.
"""

import uuid

import pytest

from app.models.job import Job, format_salary_range
from app.services.job_service import JobService
from app.services.smart_job_resolver import SmartJobResolver
from app.services.web_job_parser_service import _infer_salary
from agent.tools.search_job import search_jobs_in_db


def test_format_salary_range_variants():
    assert format_salary_range(18_000_000, 25_000_000, "VND") == "18 - 25 triệu VND"
    assert format_salary_range(15_500_000, 22_000_000, "VND") == "15.5 - 22 triệu VND"
    assert format_salary_range(20_000_000, 20_000_000, "VND") == "20 triệu VND"
    assert format_salary_range(25_000_000, None, "VND") == "Từ 25 triệu VND"
    assert format_salary_range(None, 30_000_000, "VND") == "Đến 30 triệu VND"

    assert format_salary_range(1200, 1800, "USD") == "$1,200 - $1,800"
    assert format_salary_range(2500, 2500, "USD") == "$2,500"
    assert format_salary_range(2000, None, "USD") == "Từ $2,000"
    assert format_salary_range(None, 3500, "USD") == "Đến $3,500"

    assert format_salary_range(None, None, "VND") is None
    assert format_salary_range(None, None, "USD") is None


def test_web_job_parser_infer_salary():
    assert _infer_salary("Lương: 18 - 25 triệu VND, đóng BH full") == (
        18_000_000,
        25_000_000,
        "VND",
    )
    assert _infer_salary("Thu nhập từ 30tr/tháng") == (
        30_000_000,
        None,
        "VND",
    )
    assert _infer_salary("Mức lương lên đến 45 triệu") == (
        None,
        45_000_000,
        "VND",
    )
    assert _infer_salary("Compensation: $1,500 - $2,500 gross") == (
        1500,
        2500,
        "USD",
    )
    assert _infer_salary("Salary up to $3,000 USD remote") == (
        None,
        3000,
        "USD",
    )
    assert _infer_salary("Competitive salary, negotiable") == (
        None,
        None,
        None,
    )


@pytest.fixture()
def salary_test_jobs(db_session):
    """Create isolated salary test jobs with a unique keyword tag and clean them up afterwards."""
    JobService._seed_initial_jobs_if_empty(db_session)
    tag = "SalFilterTag"
    jobs = [
        Job(
            id=uuid.uuid4(),
            source="SalaryTestSeed",
            external_id="sal_vnd_low",
            title=f"{tag} Junior Python Dev",
            company="Alpha VN",
            location="Hanoi",
            employment_type="Full-time",
            is_remote=False,
            salary_min=15_000_000,
            salary_max=20_000_000,
            salary_currency="VND",
            required_skills=["Python"],
            preferred_skills=[],
        ),
        Job(
            id=uuid.uuid4(),
            source="SalaryTestSeed",
            external_id="sal_vnd_high",
            title=f"{tag} Senior Python Dev",
            company="Beta VN",
            location="Hanoi",
            employment_type="Full-time",
            is_remote=False,
            salary_min=35_000_000,
            salary_max=50_000_000,
            salary_currency="VND",
            required_skills=["Python", "FastAPI"],
            preferred_skills=[],
        ),
        Job(
            id=uuid.uuid4(),
            source="SalaryTestSeed",
            external_id="sal_usd_mid",
            title=f"{tag} Remote Python Engineer",
            company="Global Corp",
            location="Remote",
            employment_type="Full-time",
            is_remote=True,
            salary_min=1500,
            salary_max=2500,
            salary_currency="USD",
            required_skills=["Python"],
            preferred_skills=[],
        ),
        Job(
            id=uuid.uuid4(),
            source="SalaryTestSeed",
            external_id="sal_negotiable",
            title=f"{tag} Python Tech Lead",
            company="Stealth Lab",
            location="Ho Chi Minh City",
            employment_type="Full-time",
            is_remote=False,
            salary_min=None,
            salary_max=None,
            salary_currency="VND",
            required_skills=["Python"],
            preferred_skills=[],
        ),
    ]
    for j in jobs:
        db_session.add(j)
    db_session.commit()
    try:
        yield jobs, tag
    finally:
        db_session.query(Job).filter(Job.source == "SalaryTestSeed").delete()
        db_session.commit()


def test_strict_currency_salary_filtering_and_api_responses(client, salary_test_jobs):
    seeded, tag = salary_test_jobs

    # 1. No salary filter returns all 4 tagged jobs with computed salary_range (None for negotiable)
    resp_all = client.post("/api/v1/jobs/search", json={"query": tag, "page": 1, "page_size": 10})
    assert resp_all.status_code == 200
    items_by_title = {item["title"]: item for item in resp_all.json()["items"]}
    assert len(items_by_title) == 4
    assert items_by_title[f"{tag} Junior Python Dev"]["salary_range"] == "15 - 20 triệu VND"
    assert items_by_title[f"{tag} Remote Python Engineer"]["salary_range"] == "$1,500 - $2,500"
    assert items_by_title[f"{tag} Python Tech Lead"]["salary_range"] is None

    # 2. VND filter >= 25M: only Senior Python Dev (excludes VND low, USD, and negotiable)
    resp_vnd = client.post(
        "/api/v1/jobs/search",
        json={"query": tag, "min_salary": 25_000_000, "salary_currency": "VND"},
    )
    assert resp_vnd.status_code == 200
    vnd_titles = [item["title"] for item in resp_vnd.json()["items"]]
    assert vnd_titles == [f"{tag} Senior Python Dev"]

    # 3. Default currency is VND when salary_currency omitted
    resp_default = client.post(
        "/api/v1/jobs/search",
        json={"query": tag, "min_salary": 18_000_000, "max_salary": 22_000_000},
    )
    assert resp_default.status_code == 200
    default_titles = [item["title"] for item in resp_default.json()["items"]]
    assert default_titles == [f"{tag} Junior Python Dev"]

    # 4. USD filter >= $1,000: strictly returns only USD jobs (zero VND leakage)
    resp_usd = client.post(
        "/api/v1/jobs/search",
        json={"query": tag, "min_salary": 1000, "salary_currency": "USD"},
    )
    assert resp_usd.status_code == 200
    usd_titles = [item["title"] for item in resp_usd.json()["items"]]
    assert usd_titles == [f"{tag} Remote Python Engineer"]

    # 5. Invalid min_salary > max_salary returns 422
    resp_bad = client.post(
        "/api/v1/jobs/search",
        json={"min_salary": 50_000_000, "max_salary": 20_000_000, "salary_currency": "VND"},
    )
    assert resp_bad.status_code == 422

    # 6. Job detail endpoint includes salary fields
    detail_resp = client.get(f"/api/v1/jobs/{seeded[2].id}")
    assert detail_resp.status_code == 200
    detail_data = detail_resp.json()
    assert detail_data["salary_min"] == 1500
    assert detail_data["salary_max"] == 2500
    assert detail_data["salary_currency"] == "USD"
    assert detail_data["salary_range"] == "$1,500 - $2,500"


def test_agent_tool_and_picker_include_salary(db_session, salary_test_jobs):
    seeded, tag = salary_test_jobs

    # Compact search_jobs_in_db tool with strict USD salary filter
    tool_res = search_jobs_in_db.invoke(
        {"target_role": tag, "min_salary": 2000, "salary_currency": "USD", "page_size": 5}
    )
    assert tool_res["total_items"] == 1
    assert tool_res["items"][0]["title"] == f"{tag} Remote Python Engineer"
    assert tool_res["items"][0]["salary_range"] == "$1,500 - $2,500"

    # SmartJobResolver picker options include salary_range
    options = SmartJobResolver.to_picker_options(db_session, seeded)
    ranges_by_title = {opt.title: opt.salary_range for opt in options}
    assert ranges_by_title[f"{tag} Senior Python Dev"] == "35 - 50 triệu VND"
    assert ranges_by_title[f"{tag} Python Tech Lead"] is None
