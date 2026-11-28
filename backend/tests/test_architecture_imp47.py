import pathlib
import uuid
from unittest.mock import patch

from agent.agents.responder import PASSTHROUGH
from agent.agents.supervisor import Route
from agent.checkpoint_adapter import get_checkpoint_adapter
from app.core.exceptions import (
    AppError,
    BadRequestError,
    ConflictError,
    ForbiddenError,
    InternalServerError,
    NotFoundError,
    UnauthorizedError,
)
from app.services.chat_history_service import ChatHistoryService, clear_legacy_sync_cache


BACKEND_ROOT = pathlib.Path(__file__).resolve().parents[1]


def _register_and_login(client, email: str, password: str = "StrongPass123!"):
    client.post("/api/v1/auth/register", json={"email": email, "password": password})
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_domain_exceptions_and_no_http_exception_in_services(client):
    """Services must raise AppError domain exceptions rather than FastAPI HTTPException."""
    services_dir = BACKEND_ROOT / "app" / "services"
    offenders = []
    for path in sorted(services_dir.rglob("*.py")):
        content = path.read_text(encoding="utf-8")
        if "HTTPException" in content:
            offenders.append(path.name)
    assert offenders == [], f"Found unexpected HTTPException in services: {offenders}"

    assert BadRequestError("bad").status_code == 400
    assert UnauthorizedError("unauth").status_code == 401
    assert ForbiddenError("forbidden").status_code == 403
    assert NotFoundError("missing").status_code == 404
    assert ConflictError("conflict").status_code == 409
    assert InternalServerError("oops").status_code == 500

    # Verify AppError handler translates domain errors cleanly at the HTTP layer
    headers = _register_and_login(client, f"err_{uuid.uuid4().hex[:8]}@example.com")
    missing_job = client.get(f"/api/v1/jobs/{uuid.uuid4()}", headers=headers)
    assert missing_job.status_code == 404
    assert missing_job.json()["detail"] == "Job not found."

    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "nonexistent@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401
    assert bad_login.headers.get("www-authenticate") == "Bearer"


def test_agent_layer_decoupled_from_app_main_and_scratch_files_removed():
    """Agent package must not import app.main, and scratch scripts/dead aliases must be gone."""
    agent_dir = BACKEND_ROOT / "agent"
    bad_imports = []
    for path in sorted(agent_dir.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        if "app.main" in text:
            bad_imports.append(str(path.relative_to(BACKEND_ROOT)))
    assert bad_imports == [], f"Agent files importing app.main: {bad_imports}"

    assert not (agent_dir / "tools" / "test_call.py").exists()
    assert not (agent_dir / "agents" / "example_hitl_usage.py").exists()

    assert "write_agent" not in PASSTHROUGH
    assert "saved_jobs" not in PASSTHROUGH
    assert "profile" not in PASSTHROUGH
    assert "analysis_mode" not in Route.model_fields
    assert "job_ref" not in Route.model_fields


def test_chat_history_uses_checkpoint_adapter_and_caches_legacy_sync(client):
    """ChatHistoryService uses CheckpointAdapter without raw SQL and runs legacy sync once per user."""
    service_text = (BACKEND_ROOT / "app" / "services" / "chat_history_service.py").read_text(encoding="utf-8")
    assert "checkpointer_conn" not in service_text
    assert "DELETE FROM checkpoints" not in service_text
    assert "SELECT DISTINCT thread_id" not in service_text

    clear_legacy_sync_cache()
    headers = _register_and_login(client, f"sync_{uuid.uuid4().hex[:8]}@example.com")
    adapter = get_checkpoint_adapter()

    with patch.object(adapter, "list_thread_ids", wraps=adapter.list_thread_ids) as mock_list:
        r1 = client.get("/api/v1/agent/threads", headers=headers)
        r2 = client.get("/api/v1/agent/threads", headers=headers)
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert mock_list.call_count == 1

    clear_legacy_sync_cache()


def test_thin_agent_router_and_dynamic_profile_skill_update(client):
    """Router agent.py stays under 250 lines and profile update does not hardcode Docker/K8s/Redis."""
    router_lines = (BACKEND_ROOT / "app" / "api" / "v1" / "agent.py").read_text(encoding="utf-8").splitlines()
    assert len(router_lines) < 250

    agent_chat_service_text = (BACKEND_ROOT / "app" / "services" / "agent_chat_service.py").read_text(encoding="utf-8")
    assert "Kubernetes" not in agent_chat_service_text

    headers = _register_and_login(client, f"skills_{uuid.uuid4().hex[:8]}@example.com")
    thread_id = f"th_skills_{uuid.uuid4().hex[:8]}"

    with patch("app.api.v1.agent.is_llm_configured", return_value=False):
        # Explicit skills in user query are extracted dynamically (no hardcoded Docker/K8s/Redis)
        res_explicit = client.post(
            "/api/v1/agent/chat",
            json={"query": "Thêm kỹ năng Rust, GraphQL", "thread_id": thread_id},
            headers=headers,
        )
        assert res_explicit.status_code == 200, res_explicit.text
        data_explicit = res_explicit.json()
        assert data_explicit["pending_action"]["tool_name"] == "update_user_profile_by_id"
        assert data_explicit["pending_action"]["args"]["skills"] == ["Rust", "GraphQL"]

        # Generic "cập nhật hồ sơ" without specific skills asks clarification instead of faking skills
        res_vague = client.post(
            "/api/v1/agent/chat",
            json={"query": "cập nhật hồ sơ", "thread_id": thread_id},
            headers=headers,
        )
        assert res_vague.status_code == 200, res_vague.text
        data_vague = res_vague.json()
        assert data_vague["pending_action"] is None
        assert data_vague["clarify_data"] is not None
