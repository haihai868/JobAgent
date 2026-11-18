"""
Tests verifying the Compact Tool Payload (ToolMessage Bloat Optimization).
Ensures search_jobs_in_db returns projected Tier-1 compact items (max 5 items, <= 150 char snippets,
no URLs/source in ToolMessage) while JobService with compact=False still preserves full schema.
"""

import uuid
from app.core.database import SessionLocal
from app.services.job_service import JobService
from app.schemas.job import JobSearchRequest, CompactJobSearchResponse, JobSearchResponse
from agent.tools.search_job import search_jobs_in_db


def test_agent_tool_compact_payload_structure():
    """Verify search_jobs_in_db tool returns projected compact items for Agent LLM."""
    result = search_jobs_in_db.invoke({"target_role": "Python", "page_size": 20})
    
    assert isinstance(result, dict)
    assert "items" in result
    items = result["items"]

    # AC-1: Agent tool must enforce max 5 items
    assert len(items) <= 5
    assert result.get("page_size") <= 5

    if items:
        first = items[0]
        # Required compact fields
        assert "id" in first
        assert "title" in first
        assert "company" in first
        assert "location" in first
        assert "is_remote" in first
        assert "required_skills" in first
        assert "description_snippet" in first

        # AC-2: Excluded fields from ToolMessage to save tokens
        assert "url" not in first
        assert "source" not in first
        assert "published_at" not in first
        assert "preferred_skills" not in first

        # AC-3: Description snippet truncated to <= 155 chars
        if first["description_snippet"]:
            assert len(first["description_snippet"]) <= 155

        # Required skills limited to top 5
        assert len(first["required_skills"]) <= 5


def test_service_compact_vs_full_consistency():
    """Verify JobService supports both compact=True (for Agent) and compact=False (for REST API)."""
    db = SessionLocal()
    try:
        user_id = uuid.uuid4()
        req = JobSearchRequest(target_role="Developer", page=1, page_size=20)

        # 1. Compact mode (Tier 1)
        compact_res = JobService.search_jobs(db, user_id, req, compact=True)
        assert isinstance(compact_res, CompactJobSearchResponse)
        assert len(compact_res.items) <= 5
        assert compact_res.page_size == 5

        if compact_res.items:
            compact_dict = compact_res.items[0].model_dump()
            assert "url" not in compact_dict
            assert "source" not in compact_dict

        # 2. Full mode (Tier 2 for Web API)
        full_res = JobService.search_jobs(db, user_id, req, compact=False)
        assert isinstance(full_res, JobSearchResponse)
        assert full_res.page_size == 20

        if full_res.items:
            full_dict = full_res.items[0].model_dump()
            assert "url" in full_dict
            assert "source" in full_dict
            assert "published_at" in full_dict
            assert "is_saved" in full_dict
    finally:
        db.close()
