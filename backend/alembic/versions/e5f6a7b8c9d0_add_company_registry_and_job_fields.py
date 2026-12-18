"""add_company_registry_and_job_fields

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-12-17 21:55:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e5f6a7b8c9d0"
down_revision: Union[str, None] = "d4e5f6a7b8c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _col_names(insp: sa.Inspector, table: str) -> set[str]:
    return {col["name"] for col in insp.get_columns(table)}


def _index_names(insp: sa.Inspector, table: str) -> set[str]:
    return {idx["name"] for idx in insp.get_indexes(table) if idx.get("name")}


def _fk_names(insp: sa.Inspector, table: str) -> set[str]:
    return {fk["name"] for fk in insp.get_foreign_keys(table) if fk.get("name")}


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    sm_cols = _col_names(insp, "source_monitors")
    with op.batch_alter_table("source_monitors", schema=None) as batch_op:
        if "careers_url" not in sm_cols:
            batch_op.add_column(sa.Column("careers_url", sa.String(length=512), nullable=True))
        if "last_error" not in sm_cols:
            batch_op.add_column(sa.Column("last_error", sa.Text(), nullable=True))
        if "last_jobs_count" not in sm_cols:
            batch_op.add_column(
                sa.Column("last_jobs_count", sa.Integer(), server_default="0", nullable=False)
            )
        if "total_jobs_collected" not in sm_cols:
            batch_op.add_column(
                sa.Column("total_jobs_collected", sa.Integer(), server_default="0", nullable=False)
            )

    job_cols = _col_names(insp, "jobs")
    with op.batch_alter_table("jobs", schema=None) as batch_op:
        if "department" not in job_cols:
            batch_op.add_column(sa.Column("department", sa.String(length=120), nullable=True))
        if "experience_level" not in job_cols:
            batch_op.add_column(sa.Column("experience_level", sa.String(length=64), nullable=True))

    jsr_cols = _col_names(insp, "job_source_records")
    jsr_idxs = _index_names(insp, "job_source_records")
    jsr_fks = _fk_names(insp, "job_source_records")
    with op.batch_alter_table("job_source_records", schema=None) as batch_op:
        if "monitor_id" not in jsr_cols:
            batch_op.add_column(sa.Column("monitor_id", sa.String(length=36), nullable=True))
        if "is_active" not in jsr_cols:
            batch_op.add_column(
                sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False)
            )
        if "ix_job_source_records_monitor_id" not in jsr_idxs:
            batch_op.create_index("ix_job_source_records_monitor_id", ["monitor_id"])
        if "fk_job_source_records_monitor_id" not in jsr_fks:
            batch_op.create_foreign_key(
                "fk_job_source_records_monitor_id",
                "source_monitors",
                ["monitor_id"],
                ["id"],
                ondelete="SET NULL",
            )

    cr_cols = _col_names(insp, "crawl_runs")
    cr_fks = _fk_names(insp, "crawl_runs")
    with op.batch_alter_table("crawl_runs", schema=None) as batch_op:
        if "monitor_id" not in cr_cols:
            batch_op.add_column(sa.Column("monitor_id", sa.String(length=36), nullable=True))
        if "jobs_expired" not in cr_cols:
            batch_op.add_column(
                sa.Column("jobs_expired", sa.Integer(), server_default="0", nullable=False)
            )
        if "fk_crawl_runs_monitor_id" not in cr_fks:
            batch_op.create_foreign_key(
                "fk_crawl_runs_monitor_id",
                "source_monitors",
                ["monitor_id"],
                ["id"],
                ondelete="SET NULL",
            )


def downgrade() -> None:
    with op.batch_alter_table("crawl_runs", schema=None) as batch_op:
        batch_op.drop_constraint("fk_crawl_runs_monitor_id", type_="foreignkey")
        batch_op.drop_column("jobs_expired")
        batch_op.drop_column("monitor_id")

    with op.batch_alter_table("job_source_records", schema=None) as batch_op:
        batch_op.drop_constraint("fk_job_source_records_monitor_id", type_="foreignkey")
        batch_op.drop_index("ix_job_source_records_monitor_id")
        batch_op.drop_column("is_active")
        batch_op.drop_column("monitor_id")

    with op.batch_alter_table("jobs", schema=None) as batch_op:
        batch_op.drop_column("experience_level")
        batch_op.drop_column("department")

    with op.batch_alter_table("source_monitors", schema=None) as batch_op:
        batch_op.drop_column("total_jobs_collected")
        batch_op.drop_column("last_jobs_count")
        batch_op.drop_column("last_error")
        batch_op.drop_column("careers_url")
