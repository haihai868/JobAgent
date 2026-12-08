"""Create ai_agent_logs table for Chatbot AI telemetry, HITL analytics, and user feedback.

Revision ID: 0006_add_ai_agent_logs_table
Revises: 0005_add_cv_diagnostics_columns
Create Date: 2026-12-02 21:30:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0006_add_ai_agent_logs_table"
down_revision: Union[str, Sequence[str], None] = "0005_add_cv_diagnostics_columns"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JsonType = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "ai_agent_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("thread_id", sa.String(length=128), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("route_type", sa.String(length=32), nullable=False),
        sa.Column("command_or_intent", sa.String(length=64), nullable=True),
        sa.Column("llm_provider", sa.String(length=32), nullable=True),
        sa.Column("llm_model", sa.String(length=128), nullable=True),
        sa.Column("tool_calls", JsonType, nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("total_tokens", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("error_type", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("hitl_tool_name", sa.String(length=64), nullable=True),
        sa.Column("hitl_decision", sa.String(length=32), nullable=True),
        sa.Column("feedback_rating", sa.String(length=16), nullable=True),
        sa.Column("feedback_comment", sa.String(length=500), nullable=True),
        sa.Column("feedback_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("langsmith_run_url", sa.String(length=512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_agent_logs_request_id", "ai_agent_logs", ["request_id"], unique=False)
    op.create_index("ix_ai_agent_logs_thread_id", "ai_agent_logs", ["thread_id"], unique=False)
    op.create_index("ix_ai_agent_logs_user_id", "ai_agent_logs", ["user_id"], unique=False)
    op.create_index("ix_ai_agent_logs_route_type", "ai_agent_logs", ["route_type"], unique=False)
    op.create_index("ix_ai_agent_logs_command_or_intent", "ai_agent_logs", ["command_or_intent"], unique=False)
    op.create_index("ix_ai_agent_logs_llm_provider", "ai_agent_logs", ["llm_provider"], unique=False)
    op.create_index("ix_ai_agent_logs_status", "ai_agent_logs", ["status"], unique=False)
    op.create_index("ix_ai_agent_logs_error_type", "ai_agent_logs", ["error_type"], unique=False)
    op.create_index("ix_ai_agent_logs_hitl_tool_name", "ai_agent_logs", ["hitl_tool_name"], unique=False)
    op.create_index("ix_ai_agent_logs_hitl_decision", "ai_agent_logs", ["hitl_decision"], unique=False)
    op.create_index("ix_ai_agent_logs_feedback_rating", "ai_agent_logs", ["feedback_rating"], unique=False)
    op.create_index("ix_ai_agent_logs_created_at", "ai_agent_logs", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_ai_agent_logs_created_at", table_name="ai_agent_logs")
    op.drop_index("ix_ai_agent_logs_feedback_rating", table_name="ai_agent_logs")
    op.drop_index("ix_ai_agent_logs_hitl_decision", table_name="ai_agent_logs")
    op.drop_index("ix_ai_agent_logs_hitl_tool_name", table_name="ai_agent_logs")
    op.drop_index("ix_ai_agent_logs_error_type", table_name="ai_agent_logs")
    op.drop_index("ix_ai_agent_logs_status", table_name="ai_agent_logs")
    op.drop_index("ix_ai_agent_logs_llm_provider", table_name="ai_agent_logs")
    op.drop_index("ix_ai_agent_logs_command_or_intent", table_name="ai_agent_logs")
    op.drop_index("ix_ai_agent_logs_route_type", table_name="ai_agent_logs")
    op.drop_index("ix_ai_agent_logs_user_id", table_name="ai_agent_logs")
    op.drop_index("ix_ai_agent_logs_thread_id", table_name="ai_agent_logs")
    op.drop_index("ix_ai_agent_logs_request_id", table_name="ai_agent_logs")
    op.drop_table("ai_agent_logs")
