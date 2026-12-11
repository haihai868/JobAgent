from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from agent.agents.write_db_agent import TOOL_MAP as WRITE_DB_TOOL_MAP
from agent.graph import graph, stateless_graph, memory as graph_checkpointer
from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.rate_limit import rate_limit_chat
from app.integrations.llm import is_llm_configured
from app.models.user import User
from app.schemas.admin_ai import AgentFeedbackRequest, AgentFeedbackResponse
from app.schemas.agent import (
    ChatRequest,
    ChatResponse,
    HistoryMessageItem,
    PreferencesUpdateRequest,
    ResumeRequest,
    ResumeResponse,
    ThreadDetailResponse,
    ThreadListResponse,
    ThreadSummaryItem,
)
from app.services.agent_chat_service import AgentChatService, assert_thread_access
from app.services.ai_telemetry_service import AITelemetryService
from app.services.chat_history_service import ChatHistoryService

router = APIRouter(prefix="/agent", tags=["Chatbot Agent"])


@router.post("/chat", response_model=ChatResponse, dependencies=[Depends(rate_limit_chat)])
def chat_with_agent(
    request: ChatRequest,
    http_request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Handle multi-turn Chatbot AI interactions, slash commands, analysis, and history persistence."""
    return AgentChatService.handle_chat(
        db=db,
        request=request,
        current_user=current_user,
        background_tasks=background_tasks,
        request_id=getattr(http_request.state, "request_id", None),
        llm_configured=is_llm_configured(),
        graph_runner=graph,
        stateless_runner=stateless_graph,
        history_service=ChatHistoryService,
    )


@router.post("/chat/stream", dependencies=[Depends(rate_limit_chat)])
async def stream_chat_with_agent(
    request: ChatRequest,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Stream Chatbot AI status updates, real LLM tokens, and structured final_result over SSE."""
    user_id, effective_thread_id = AgentChatService.prepare_stream_turn(
        db=db,
        request=request,
        current_user=current_user,
    )
    event_gen = AgentChatService.stream_chat_events(
        request=request,
        user_id=user_id,
        effective_thread_id=effective_thread_id,
        http_request=http_request,
        request_id=getattr(http_request.state, "request_id", None),
        llm_configured=is_llm_configured(),
        graph_runner=graph,
        stateless_runner=stateless_graph,
        history_service=ChatHistoryService,
    )
    return StreamingResponse(
        event_gen,
        media_type="text/event-stream; charset=utf-8",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/resume", response_model=ResumeResponse)
def resume_agent_action(
    request: ResumeRequest,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Resume an interrupted or staged HITL action with verified thread ownership."""
    return AgentChatService.resume_action(
        db=db,
        request=request,
        current_user=current_user,
        request_id=getattr(http_request.state, "request_id", None),
        graph_runner=graph,
        write_tool_map=WRITE_DB_TOOL_MAP,
        history_service=ChatHistoryService,
    )


@router.post("/feedback", response_model=AgentFeedbackResponse)
def submit_agent_feedback(
    payload: AgentFeedbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Submit or update user satisfaction feedback (UP/DOWN) for a Chatbot AI turn."""
    return AITelemetryService.submit_feedback(
        db,
        log_id=payload.log_id,
        rating=payload.rating,
        comment=payload.comment,
        current_user=current_user,
    )


@router.get("/threads", response_model=ThreadListResponse)
def list_chat_threads(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List saved conversation threads belonging to the authenticated user."""
    threads = ChatHistoryService.list_threads(db, current_user.id)
    return ThreadListResponse(threads=[ThreadSummaryItem(**t) for t in threads])


@router.get("/threads/{thread_id}", response_model=ThreadDetailResponse)
def get_chat_thread_detail(
    thread_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Load full conversation history and sync persisted search_ctx back to the session."""
    return AgentChatService.get_thread_detail(
        db=db,
        current_user=current_user,
        thread_id=thread_id,
        graph_runner=graph,
    )


@router.delete("/threads/{thread_id}")
def delete_chat_thread(
    thread_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a conversation thread owned by the authenticated user."""
    ChatHistoryService.delete_thread(db, current_user.id, thread_id)
    return {"message": "Đã xóa đoạn hội thoại thành công.", "thread_id": thread_id}


@router.get("/memory")
def get_agent_memory(
    thread_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve short-term and long-term memory state for UI inspection."""
    return AgentChatService.get_memory_state(
        db=db,
        current_user=current_user,
        thread_id=thread_id,
        graph_runner=graph,
    )


@router.post("/memory/preferences")
def update_user_preferences_endpoint(
    request: PreferencesUpdateRequest,
    current_user: User = Depends(get_current_user),
):
    """Update user long-term preferences directly from the UI."""
    return AgentChatService.update_preferences(current_user=current_user, request=request)


@router.delete("/memory")
def clear_agent_memory(
    scope: str = "long_term",
    thread_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Clear long-term and/or short-term memory store for the authenticated user."""
    return AgentChatService.clear_memory(
        db=db,
        current_user=current_user,
        scope=scope,
        thread_id=thread_id,
        checkpointer=graph_checkpointer,
    )
