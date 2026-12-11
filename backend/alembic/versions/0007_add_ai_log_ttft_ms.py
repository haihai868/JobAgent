"""Add nullable ttft_ms column to ai_agent_logs for SSE TTFT telemetry (IMP-26).

Revision ID: 0007_add_ai_log_ttft_ms
Revises: 0006_add_ai_agent_logs_table
Create Date: 2026-12-11 14:40:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0007_add_ai_log_ttft_ms"
down_revision: Union[str, Sequence[str], None] = "0006_add_ai_agent_logs_table"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("ai_agent_logs") as batch_op:
        batch_op.add_column(sa.Column("ttft_ms", sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("ai_agent_logs") as batch_op:
        batch_op.drop_column("ttft_ms")
