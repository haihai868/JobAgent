import uuid
import pytest
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

from agent.memory import (
    is_dialogue_message,
    filter_dialogue_messages,
    partition_messages_for_window,
    summarize_conversation_turns,
    build_memory_context_messages,
    estimate_tokens,
    DEFAULT_WINDOW_SIZE,
    PersistentLongTermStore,
    get_user_long_term_preferences,
    save_user_long_term_preferences,
    record_episodic_event,
    get_user_episodic_events,
    clear_user_long_term_memory,
    extract_and_save_user_preferences,
    build_long_term_memory_block,
    long_term_store,
)
from agent.state import AgentState
from agent.agents.supervisor import supervisor


def test_dialogue_message_filtering():
    """Verify that internal worker outputs are evicted while human-assistant dialogue is preserved."""
    msgs = [
        HumanMessage(content="Tìm việc Python"),
        AIMessage(content='{"items": [{"id": "123", "title": "Python Dev"}]}', name="job_search"),
        AIMessage(content="Tôi đã tìm thấy 1 việc làm Python phù hợp.", name="responder"),
        HumanMessage(content="Lưu job đó giúp tôi"),
        AIMessage(content='{"status": "staged"}', name="write_db_agent"),
        AIMessage(content="Đã lưu việc làm thành công.", name="responder"),
    ]

    clean = filter_dialogue_messages(msgs)
    assert len(clean) == 4
    # Ensure all kept messages are either Human or final responder
    for m in clean:
        assert is_dialogue_message(m)
        if isinstance(m, AIMessage):
            assert m.name in {None, "", "responder"}


def test_sliding_window_partitioning():
    """Verify messages partitioning into older turns and recent sliding window turns."""
    # Create 10 dialogue messages (5 turns)
    messages = []
    for i in range(1, 11):
        if i % 2 == 1:
            messages.append(HumanMessage(content=f"User turn {i}"))
        else:
            messages.append(AIMessage(content=f"AI turn {i}", name="responder"))

    window_size = 4
    old_msgs, recent_msgs = partition_messages_for_window(messages, window_size=window_size)

    assert len(recent_msgs) == 4
    assert len(old_msgs) == 6
    assert recent_msgs[-1].content == "AI turn 10"
    assert recent_msgs[0].content == "User turn 7"
    assert old_msgs[0].content == "User turn 1"


def test_incremental_conversation_summarization():
    """Verify older dialogue turns are condensed into a structured session summary."""
    old_msgs = [
        HumanMessage(content="Tôi đang tìm việc Senior Python Developer tại TP.HCM"),
        AIMessage(content="Dưới đây là 3 vị trí Senior Python tại TP.HCM...", name="responder"),
        HumanMessage(content="Tôi chỉ quan tâm việc Remote lương trên 30 triệu"),
        AIMessage(content="Đã lọc các vị trí Remote mức lương > 30M.", name="responder"),
    ]

    # First round summarization
    summary_1 = summarize_conversation_turns(old_msgs, existing_summary=None)
    assert len(summary_1) > 0
    assert "Python" in summary_1 or "Remote" in summary_1

    # Second round incremental summarization
    newer_old_msgs = [
        HumanMessage(content="Tôi đã lưu công việc SmartTech vào danh sách quan tâm"),
        AIMessage(content="Đã lưu SmartTech thành công.", name="responder"),
    ]
    summary_2 = summarize_conversation_turns(newer_old_msgs, existing_summary=summary_1)
    assert len(summary_2) >= len(summary_1)


def test_build_memory_context_messages():
    """Verify prompt synthesis with sliding window and session summary injection."""
    system_prompt = "You are a helpful job assistant."
    summary = "- Người dùng: Senior Python Dev\n- Tiêu chí: Remote, lương > 30M"
    messages = [
        HumanMessage(content="User turn 1"),
        AIMessage(content="AI turn 1", name="responder"),
        HumanMessage(content="User turn 2"),
        AIMessage(content="AI turn 2", name="responder"),
        HumanMessage(content="User turn 3"),
        AIMessage(content="AI turn 3", name="responder"),
        HumanMessage(content="User turn 4 (latest)"),
    ]

    context_msgs = build_memory_context_messages(
        system_prompt=system_prompt,
        messages=messages,
        session_summary=summary,
        window_size=4,
    )

    # First message should be enriched SystemMessage
    assert isinstance(context_msgs[0], SystemMessage)
    assert "You are a helpful job assistant." in context_msgs[0].content
    assert "[TÓM TẮT NGỮ CẢNH HỘI THOẠI TRƯỚC ĐÓ (SHORT-TERM SESSION MEMORY)]" in context_msgs[0].content
    assert summary in context_msgs[0].content

    # The rest should be sliding window messages (at most 4 recent messages)
    dialogue_in_context = context_msgs[1:]
    assert len(dialogue_in_context) <= 4
    assert dialogue_in_context[-1].content == "User turn 4 (latest)"


def test_slash_clear_resets_session_summary_and_search_ctx(db_session):
    """Verify /clear via AgentChatService._handle_slash_or_mock_turn resets session_summary and search_ctx."""
    from unittest.mock import MagicMock
    from app.services.agent_chat_service import AgentChatService

    uid = uuid.uuid4()
    tid = f"th_clear_{uuid.uuid4().hex[:8]}"
    mock_graph = MagicMock()
    mock_graph.get_state.return_value = None

    res = AgentChatService._handle_slash_or_mock_turn(
        db=db_session,
        user_id=uid,
        thread_id=tid,
        query="/clear",
        graph_runner=mock_graph,
    )
    assert "bộ nhớ dài hạn vẫn được bảo toàn" in res.final_answer.lower()
    assert mock_graph.update_state.call_count == 1
    updated_vals = mock_graph.update_state.call_args[0][1]
    assert updated_vals["session_summary"] is None
    assert updated_vals["search_ctx"] == {"criteria": {}, "result_job_ids": [], "source": "user", "items": []}


def test_persistent_long_term_store_disk_sync(tmp_path):
    """Verify PersistentLongTermStore persists namespaces across restarts via SQLite."""
    db_file = str(tmp_path / "test_lt_store.sqlite")
    store_1 = PersistentLongTermStore(db_path=db_file)
    save_user_long_term_preferences(
        "user_disk_test",
        {"workplace_type": "Remote", "min_salary": 35000000, "preferred_locations": ["Hanoi"]},
        store=store_1,
    )
    record_episodic_event(
        "user_disk_test",
        "JOB_SEARCH",
        "Tìm việc Python Remote lương >= 35M tại Hà Nội",
        store=store_1,
    )

    # Re-instantiate store from disk to simulate server restart
    store_2 = PersistentLongTermStore(db_path=db_file)
    prefs = get_user_long_term_preferences("user_disk_test", store=store_2)
    assert prefs["workplace_type"] == "Remote"
    assert prefs["min_salary"] == 35000000
    assert "Hanoi" in prefs["preferred_locations"]

    events = get_user_episodic_events("user_disk_test", store=store_2)
    assert len(events) == 1
    assert events[0]["event_type"] == "JOB_SEARCH"
    assert "35M" in events[0]["summary"]


def test_implicit_preference_extraction(tmp_path):
    """Verify automatic preference extraction from user conversation messages."""
    db_file = str(tmp_path / "test_extract.sqlite")
    store = PersistentLongTermStore(db_path=db_file)

    text = "Mình là Backend Developer, chỉ muốn tìm việc làm Remote tại Hà Nội hoặc TP.HCM, kỹ năng Python, FastAPI và Docker, lương trên 30 triệu, ưu tiên công ty Product."
    prefs = extract_and_save_user_preferences("user_extract_1", text, store=store)

    assert prefs.get("workplace_type") == "Remote"
    assert prefs.get("min_salary") == 30000000
    assert "Hanoi" in prefs.get("preferred_locations", [])
    assert "Ho Chi Minh City" in prefs.get("preferred_locations", [])
    assert "Python" in prefs.get("preferred_skills", [])
    assert "FastAPI" in prefs.get("preferred_skills", [])
    assert "Docker" in prefs.get("preferred_skills", [])
    assert "Backend Developer" in prefs.get("target_roles", [])
    assert "Ưu tiên công ty Product" in prefs.get("career_notes", [])


def test_cross_thread_long_term_memory_injection(tmp_path):
    """Verify preferences saved in one thread are injected into SystemMessage of a new thread."""
    db_file = str(tmp_path / "test_cross_thread.sqlite")
    store = PersistentLongTermStore(db_path=db_file)

    # Thread 1: User states preferences
    extract_and_save_user_preferences(
        "user_cross_1",
        "Tôi muốn tìm việc AI Engineer làm Hybrid ở Đà Nẵng, lương tối thiểu 40 triệu, kỹ năng PyTorch và LangChain.",
        store=store,
    )
    record_episodic_event(
        "user_cross_1",
        "JOB_SEARCH",
        "Đã tìm kiếm vị trí AI Engineer tại Đà Nẵng (3 kết quả)",
        store=store,
    )

    # Thread 2: Brand new session (empty short-term session_summary, only 1 new message)
    new_thread_messages = [HumanMessage(content="Gợi ý việc làm phù hợp với tôi hôm nay")]
    context_msgs = build_memory_context_messages(
        system_prompt="You are JobAgent.",
        messages=new_thread_messages,
        session_summary=None,
        user_id="user_cross_1",
        store=store,
    )

    sys_content = context_msgs[0].content
    assert "[HỒ SƠ & BỘ NHỚ DÀI HẠN CỦA NGƯỜI DÙNG (LONG-TERM MEMORY)]" in sys_content
    assert "Hybrid" in sys_content
    assert "Da Nang" in sys_content
    assert "40 triệu VND" in sys_content
    assert "PyTorch" in sys_content
    assert "AI Engineer" in sys_content


def test_clear_preserves_long_term_while_clear_all_resets_both(db_session):
    """Verify /clear keeps Long-Term Memory intact while /clear all wipes both Short-Term and Long-Term."""
    from unittest.mock import MagicMock
    from app.services.agent_chat_service import AgentChatService

    uid_obj = uuid.uuid4()
    uid = str(uid_obj)
    tid = f"th_clear_all_{uuid.uuid4().hex[:8]}"
    save_user_long_term_preferences(uid, {"workplace_type": "Remote", "min_salary": 25000000})

    mock_graph = MagicMock()
    mock_graph.get_state.return_value = None

    # 1. /clear only resets short-term session memory
    AgentChatService._handle_slash_or_mock_turn(
        db=db_session,
        user_id=uid_obj,
        thread_id=tid,
        query="/clear",
        graph_runner=mock_graph,
    )
    assert mock_graph.update_state.call_args[0][1].get("session_summary") is None
    assert get_user_long_term_preferences(uid).get("workplace_type") == "Remote"

    # 2. /clear all wipes both short-term and long-term memory
    AgentChatService._handle_slash_or_mock_turn(
        db=db_session,
        user_id=uid_obj,
        thread_id=tid,
        query="/clear all",
        graph_runner=mock_graph,
    )
    assert mock_graph.update_state.call_args[0][1].get("session_summary") is None
    assert get_user_long_term_preferences(uid) == {}


def test_agent_memory_api_endpoints(client):
    """Verify GET, POST, and DELETE /api/v1/agent/memory endpoints with auth and guest access."""
    # 0. Register and login a test user
    reg_payload = {"email": "memory_user@example.com", "password": "Password123!", "full_name": "Memory User"}
    client.post("/api/v1/auth/register", json=reg_payload)
    login_res = client.post("/api/v1/auth/login", json={"email": "memory_user@example.com", "password": "Password123!"})
    token = login_res.json()["access_token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    # 1. Update preferences via API (Authenticated)
    payload = {
        "target_roles": ["Senior Backend Engineer"],
        "preferred_skills": ["Golang", "Kubernetes"],
        "preferred_locations": ["Ho Chi Minh City"],
        "workplace_type": "Hybrid",
        "min_salary": 35000000,
    }
    post_res = client.post("/api/v1/agent/memory/preferences", json=payload, headers=auth_headers)
    assert post_res.status_code == 200
    assert post_res.json()["preferences"]["workplace_type"] == "Hybrid"
    assert "Golang" in post_res.json()["preferences"]["preferred_skills"]

    # 2. Get memory state (Authenticated)
    get_res = client.get("/api/v1/agent/memory", headers=auth_headers)
    assert get_res.status_code == 200
    data = get_res.json()
    assert "short_term" in data
    assert "long_term" in data
    assert data["long_term"]["preferences"]["min_salary"] == 35000000
    assert data["short_term"]["window_size"] == 6

    # 3. Unauthenticated Guest cannot access memory or update preferences
    guest_res = client.get("/api/v1/agent/memory")
    assert guest_res.status_code == 401
    guest_post = client.post("/api/v1/agent/memory/preferences", json={"workplace_type": "Remote"})
    assert guest_post.status_code == 401

    # 4. Clear memory (Authenticated)
    del_res = client.delete("/api/v1/agent/memory?scope=long_term", headers=auth_headers)
    assert del_res.status_code == 200

    # 5. Verify cleared for user
    get_res2 = client.get("/api/v1/agent/memory", headers=auth_headers)
    assert get_res2.status_code == 200
    assert get_res2.json()["long_term"]["preferences"] == {}


def test_summarize_incremental_window_batches_only_new_messages():
    """Verify summarize_incremental_window only summarizes newly evicted messages in batches."""
    from agent.memory import summarize_incremental_window

    # 8 dialogue messages with window_size=4 -> 4 old messages (meets batch_size=4)
    msgs = [
        HumanMessage(content="User 1"),
        AIMessage(content="AI 1", name="responder"),
        HumanMessage(content="User 2"),
        AIMessage(content="AI 2", name="responder"),
        HumanMessage(content="User 3"),
        AIMessage(content="AI 3", name="responder"),
        HumanMessage(content="User 4"),
        AIMessage(content="AI 4", name="responder"),
    ]
    summary_1, count_1 = summarize_incremental_window(
        msgs, existing_summary=None, summarized_count=0, window_size=4, batch_size=4
    )
    assert count_1 == 4
    assert summary_1

    # Add 2 more messages (10 total -> 6 old, delta = 2 < batch_size=4) -> should NOT re-summarize
    msgs.extend([HumanMessage(content="User 5"), AIMessage(content="AI 5", name="responder")])
    summary_2, count_2 = summarize_incremental_window(
        msgs, existing_summary=summary_1, summarized_count=count_1, window_size=4, batch_size=4
    )
    assert count_2 == 4
    assert summary_2 == summary_1

    # Add 2 more messages (12 total -> 8 old, delta = 4 >= batch_size=4) -> summarizes only delta
    msgs.extend([HumanMessage(content="User 6"), AIMessage(content="AI 6", name="responder")])
    summary_3, count_3 = summarize_incremental_window(
        msgs, existing_summary=summary_2, summarized_count=count_2, window_size=4, batch_size=4
    )
    assert count_3 == 8
    assert len(summary_3) >= len(summary_2)


def test_short_term_memory_api_get_and_delete_thread(client):
    """Verify GET /memory handles session_summary=None and DELETE ?scope=short_term clears SqliteSaver for owner."""
    from agent.graph import graph

    client.post(
        "/api/v1/auth/register",
        json={"email": "stm_owner@example.com", "password": "Password123!", "full_name": "STM Owner"},
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "stm_owner@example.com", "password": "Password123!"},
    )
    auth_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}
    uid = client.get("/api/v1/auth/me", headers=auth_headers).json()["id"]

    tid = f"test-stm-delete-thread-{uuid.uuid4().hex[:6]}"
    config = {"configurable": {"thread_id": tid}}
    graph.update_state(
        config,
        {
            "user_id": uid,
            "messages": [
                HumanMessage(content="Tìm việc Python"),
                AIMessage(content="Đây là 3 việc làm Python.", name="responder"),
            ],
            "session_summary": None,
        },
    )

    get_res = client.get(f"/api/v1/agent/memory?thread_id={tid}", headers=auth_headers)
    assert get_res.status_code == 200
    stm = get_res.json()["short_term"]
    assert stm["active_turns_count"] == 2
    assert stm["session_summary"] == ""
    assert stm["estimated_tokens"] > 0

    del_res = client.delete(
        f"/api/v1/agent/memory?scope=short_term&thread_id={tid}",
        headers=auth_headers,
    )
    assert del_res.status_code == 200

    snap_after = graph.get_state(config)
    assert not snap_after.values


def test_long_term_preference_extraction_avoids_false_positives(tmp_path):
    """Verify bare 'go' and casual exploratory searches do not pollute Long-Term Memory."""
    db_file = str(tmp_path / "test_ltm_fp.sqlite")
    store = PersistentLongTermStore(db_path=db_file)

    # 1. English word 'go' should NOT trigger Golang skill
    prefs_1 = extract_and_save_user_preferences(
        "user_fp_1", "I want to go to sleep now, let's go!", store=store
    )
    assert "Golang" not in prefs_1.get("preferred_skills", [])

    # 2. Casual search without personal preference cues should NOT overwrite target_roles
    prefs_2 = extract_and_save_user_preferences(
        "user_fp_1", "tìm thử job backend ở hà nội xem sao", store=store
    )
    assert prefs_2.get("target_roles", []) == []
    assert prefs_2.get("preferred_locations", []) == []


def test_long_term_memory_cache_and_invalidation(tmp_path, monkeypatch):
    """Verify build_long_term_memory_block caches per user and invalidates on preference mutation."""
    from agent import memory as mem_mod

    db_file = str(tmp_path / "test_ltm_cache.sqlite")
    store = PersistentLongTermStore(db_path=db_file)
    uid = "user_cache_1"
    save_user_long_term_preferences(uid, {"workplace_type": "Remote"}, store=store)

    call_count = 0
    orig_fetch = mem_mod._fetch_domain_profile_and_saved_summary

    def counted_fetch(user_id: str):
        nonlocal call_count
        call_count += 1
        return orig_fetch(user_id)

    monkeypatch.setattr(mem_mod, "_fetch_domain_profile_and_saved_summary", counted_fetch)

    block_1 = build_long_term_memory_block(uid, store=store)
    block_2 = build_long_term_memory_block(uid, store=store)
    assert block_1 == block_2
    assert call_count == 1

    # Saving new preferences should invalidate cache and trigger fresh fetch
    save_user_long_term_preferences(uid, {"workplace_type": "Hybrid"}, store=store)
    block_3 = build_long_term_memory_block(uid, store=store)
    assert "Hybrid" in block_3
    assert call_count == 2


def test_implicit_preference_extraction_remote_only_quan_tam(tmp_path):
    """Verify 'chỉ quan tâm' extracts remote preference while casual 'quan tâm job' does not."""
    db_file = str(tmp_path / "test_quan_tam.sqlite")
    store = PersistentLongTermStore(db_path=db_file)

    prefs_1 = extract_and_save_user_preferences(
        "user_qt_1", "Tôi chỉ quan tâm các việc làm remote hoàn toàn", store=store
    )
    assert prefs_1.get("workplace_type") == "Remote"

    prefs_2 = extract_and_save_user_preferences(
        "user_qt_2", "Tôi quan tâm công việc số 1", store=store
    )
    assert prefs_2 == {}


def test_ltm_block_separates_preferred_skills_under_work_preferences(tmp_path, monkeypatch):
    """Verify explicit LTM preferred_skills remain visible under Sở thích làm việc even with 12+ profile skills."""
    from agent import memory as mem_mod

    db_file = str(tmp_path / "test_ltm_split.sqlite")
    store = PersistentLongTermStore(db_path=db_file)
    uid = "user_split_1"
    save_user_long_term_preferences(
        uid,
        {"workplace_type": "Remote", "preferred_skills": ["PostgreSQL"]},
        store=store,
    )

    profile_12 = [f"Skill_{i}" for i in range(1, 13)]
    monkeypatch.setattr(
        mem_mod,
        "_fetch_domain_profile_and_saved_summary",
        lambda _uid: {"profile_roles": ["Software Engineer"], "profile_skills": profile_12},
    )

    block = build_long_term_memory_block(uid, store=store)
    assert "- Kỹ năng cốt lõi (Hồ sơ):" in block
    pref_line = next(
        (line for line in block.splitlines() if line.startswith("- Sở thích làm việc:")),
        "",
    )
    assert "Hình thức: Remote" in pref_line
    assert "Kỹ năng ưu tiên: PostgreSQL" in pref_line




