"""add_user_email_verification_and_reset

Revision ID: b7c8d9e0f1a2
Revises: a942aad8eec8
Create Date: 2026-12-15 00:25:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7c8d9e0f1a2"
down_revision: Union[str, None] = "a942aad8eec8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("is_verified", sa.Boolean(), server_default=sa.false(), nullable=False)
        )
        batch_op.add_column(sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(
            sa.Column("verification_code_hash", sa.String(length=128), nullable=True)
        )
        batch_op.add_column(
            sa.Column("verification_expires_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(sa.Column("reset_code_hash", sa.String(length=128), nullable=True))
        batch_op.add_column(
            sa.Column("reset_expires_at", sa.DateTime(timezone=True), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_column("reset_expires_at")
        batch_op.drop_column("reset_code_hash")
        batch_op.drop_column("verification_expires_at")
        batch_op.drop_column("verification_code_hash")
        batch_op.drop_column("verified_at")
        batch_op.drop_column("is_verified")
