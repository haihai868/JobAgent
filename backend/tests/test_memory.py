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


def test_supervisor_clears_summary_on_reset():
    """Verify /clear or /reset slash command resets session_summary in state."""
    state: AgentState = {
        "messages": [HumanMessage(content="/clear")],
        "user_query": "/clear",
        "user_id": "test_user",
        "final_answer": None,
        "search_ctx": {"criteria": {"skills": ["Python"]}, "result_job_ids": ["1"], "source": "user"},
        "hops": 0,
        "error": None,
        "missing_fields": None,
        "next": None,
        "pending_action": None,
        "hitl_confirmed": None,
        "session_summary": "- Người dùng tìm việc Python trước đó",
    }

    cmd = supervisor(state)
    assert cmd.goto == "responder"
    assert cmd.update.get("session_summary") is None
    assert cmd.update.get("search_ctx") == {"criteria": {}, "result_job_ids": [], "source": "user"}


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


def test_clear_preserves_long_term_while_clear_all_resets_both():
    """Verify /clear keeps Long-Term Memory intact while /clear all wipes both Short-Term and Long-Term."""
    uid = "user_clear_test"
    save_user_long_term_preferences(uid, {"workplace_type": "Remote", "min_salary": 25000000})

    # 1. /clear only resets short-term session memory
    state_clear: AgentState = {
        "messages": [HumanMessage(content="/clear")],
        "user_query": "/clear",
        "user_id": uid,
        "final_answer": None,
        "search_ctx": {"criteria": {}, "result_job_ids": [], "source": "user"},
        "hops": 0,
        "error": None,
        "missing_fields": None,
        "next": None,
        "pending_action": None,
        "hitl_confirmed": None,
        "session_summary": "Tóm tắt phiên ngắn hạn",
    }
    cmd_1 = supervisor(state_clear)
    assert cmd_1.update.get("session_summary") is None
    assert get_user_long_term_preferences(uid).get("workplace_type") == "Remote"

    # 2. /clear all wipes both short-term and long-term memory
    state_clear_all: AgentState = {
        **state_clear,
        "messages": [HumanMessage(content="/clear all")],
        "user_query": "/clear all",
    }
    cmd_2 = supervisor(state_clear_all)
    assert cmd_2.update.get("session_summary") is None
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

    # 3. Get memory state for unauthenticated Guest -> Long-term memory is empty
    guest_res = client.get("/api/v1/agent/memory")
    assert guest_res.status_code == 200
    guest_data = guest_res.json()
    assert guest_data["user_id"] is None
    assert guest_data["long_term"]["preferences"] == {}
    assert guest_data["long_term"]["episodic_events"] == []

    # 4. Clear memory (Authenticated)
    del_res = client.delete("/api/v1/agent/memory?scope=long_term", headers=auth_headers)
    assert del_res.status_code == 200

    # 5. Verify cleared for user
    get_res2 = client.get("/api/v1/agent/memory", headers=auth_headers)
    assert get_res2.status_code == 200
    assert get_res2.json()["long_term"]["preferences"] == {}


