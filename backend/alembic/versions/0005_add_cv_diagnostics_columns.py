"""Add CV processing diagnostics columns (error_code, error_message, retry_count, processing_duration_ms).

Revision ID: 0005_add_cv_diagnostics_columns
Revises: 0004_add_job_lifecycle_columns
Create Date: 2026-12-02 13:40:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005_add_cv_diagnostics_columns"
down_revision: Union[str, Sequence[str], None] = "0004_add_job_lifecycle_columns"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("cvs", schema=None) as batch_op:
        batch_op.add_column(sa.Column("error_code", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("error_message", sa.Text(), nullable=True))
        batch_op.add_column(
            sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0")
        )
        batch_op.add_column(sa.Column("processing_duration_ms", sa.Integer(), nullable=True))
        batch_op.create_index("ix_cvs_error_code", ["error_code"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("cvs", schema=None) as batch_op:
        batch_op.drop_index("ix_cvs_error_code")
        batch_op.drop_column("processing_duration_ms")
        batch_op.drop_column("retry_count")
        batch_op.drop_column("error_message")
        batch_op.drop_column("error_code")
