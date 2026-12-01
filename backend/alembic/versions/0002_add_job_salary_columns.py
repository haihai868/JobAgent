"""Add salary_min, salary_max, salary_currency columns to jobs table.

Revision ID: 0002_add_job_salary
Revises: 0001_baseline
Create Date: 2026-12-01 15:05:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002_add_job_salary"
down_revision: Union[str, Sequence[str], None] = "0001_baseline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("jobs", schema=None) as batch_op:
        batch_op.add_column(sa.Column("salary_min", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("salary_max", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("salary_currency", sa.String(length=16), nullable=True))
        batch_op.create_index("ix_jobs_salary_min", ["salary_min"], unique=False)
        batch_op.create_index("ix_jobs_salary_max", ["salary_max"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("jobs", schema=None) as batch_op:
        batch_op.drop_index("ix_jobs_salary_max")
        batch_op.drop_index("ix_jobs_salary_min")
        batch_op.drop_column("salary_currency")
        batch_op.drop_column("salary_max")
        batch_op.drop_column("salary_min")
