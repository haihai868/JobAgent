import uuid
from datetime import datetime, timezone
from enum import Enum
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, Uuid
from app.core.database import Base, JsonType


class AIRouteType(str, Enum):
    SLASH = "slash"
    GRAPH_STATEFUL = "graph_stateful"
    GRAPH_STATELESS = "graph_stateless"
    HITL_RESUME = "hitl_resume"


class AIExecutionStatus(str, Enum):
    SUCCESS = "SUCCESS"
    INTERRUPTED = "INTERRUPTED"
    ERROR = "ERROR"
    CANCELLED = "CANCELLED"


class AIErrorType(str, Enum):
    RATE_LIMIT_429 = "RATE_LIMIT_429"
    LLM_TIMEOUT = "LLM_TIMEOUT"
    INVALID_STRUCTURED_OUTPUT = "INVALID_STRUCTURED_OUTPUT"
    TOOL_ERROR = "TOOL_ERROR"
    HITL_VALIDATION_ERROR = "HITL_VALIDATION_ERROR"
    GRAPH_ERROR = "GRAPH_ERROR"


class AIAgentLog(Base):
    """
    Privacy-first internal telemetry log for Chatbot AI executions, HITL decisions, and user feedback.

    PRIVACY INVARIANT:
    - Never stores raw user query text, assistant response text, CV text, or sensitive tool arguments.
    """

    __tablename__ = "ai_agent_logs"

    id = Column(Uuid, primary_key=True, default=uuid.uuid4)
    request_id = Column(String(64), nullable=True, index=True)
    thread_id = Column(String(128), nullable=True, index=True)
    user_id = Column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    route_type = Column(String(32), nullable=False, index=True)
    command_or_intent = Column(String(64), nullable=True, index=True)
    llm_provider = Column(String(32), nullable=True, index=True)
    llm_model = Column(String(128), nullable=True)

    # Compact list of {"name": str, "status": "ok"|"error", "duration_ms": int}
    tool_calls = Column(JsonType, default=list, nullable=False)

    input_tokens = Column(Integer, nullable=True)
    output_tokens = Column(Integer, nullable=True)
    total_tokens = Column(Integer, nullable=True)
    latency_ms = Column(Integer, nullable=False, default=0)
    ttft_ms = Column(Integer, nullable=True)

    status = Column(String(32), nullable=False, default=AIExecutionStatus.SUCCESS.value, index=True)
    error_type = Column(String(64), nullable=True, index=True)
    error_message = Column(Text, nullable=True)

    hitl_tool_name = Column(String(64), nullable=True, index=True)
    hitl_decision = Column(String(32), nullable=True, index=True)  # PENDING, APPROVED, CANCELLED

    feedback_rating = Column(String(16), nullable=True, index=True)  # UP, DOWN
    feedback_comment = Column(String(500), nullable=True)
    feedback_at = Column(DateTime(timezone=True), nullable=True)

    langsmith_run_url = Column(String(512), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
