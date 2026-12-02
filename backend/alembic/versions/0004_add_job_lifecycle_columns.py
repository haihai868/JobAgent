"""Add job lifecycle and deduplication columns (status, expires_at, canonical_hash, duplicate_of_id).

Revision ID: 0004_add_job_lifecycle_columns
Revises: 0003_add_admin_rbac_and_audit
Create Date: 2026-12-02 13:35:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0004_add_job_lifecycle_columns"
down_revision: Union[str, Sequence[str], None] = "0003_add_admin_rbac_and_audit"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("jobs", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("status", sa.String(length=32), nullable=False, server_default="ACTIVE")
        )
        batch_op.add_column(sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("canonical_hash", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("duplicate_of_id", sa.Uuid(), nullable=True))
        batch_op.create_foreign_key(
            "fk_jobs_duplicate_of_id_jobs",
            "jobs",
            ["duplicate_of_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index("ix_jobs_status", ["status"], unique=False)
        batch_op.create_index("ix_jobs_expires_at", ["expires_at"], unique=False)
        batch_op.create_index("ix_jobs_canonical_hash", ["canonical_hash"], unique=False)
        batch_op.create_index("ix_jobs_duplicate_of_id", ["duplicate_of_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("jobs", schema=None) as batch_op:
        batch_op.drop_index("ix_jobs_duplicate_of_id")
        batch_op.drop_index("ix_jobs_canonical_hash")
        batch_op.drop_index("ix_jobs_expires_at")
        batch_op.drop_index("ix_jobs_status")
        batch_op.drop_constraint("fk_jobs_duplicate_of_id_jobs", type_="foreignkey")
        batch_op.drop_column("duplicate_of_id")
        batch_op.drop_column("canonical_hash")
        batch_op.drop_column("expires_at")
        batch_op.drop_column("status")
