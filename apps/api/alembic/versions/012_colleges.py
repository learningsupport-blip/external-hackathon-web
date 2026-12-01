"""Colleges an administrator can add or remove.

Revision ID: 012_colleges
Revises: 011_employee_id
"""

import sqlalchemy as sa
from alembic import op

from app.accounts import UNIVERSITIES

revision = "012_colleges"
down_revision = "011_employee_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "colleges",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("name", name="uq_colleges_name"),
    )
    op.bulk_insert(
        sa.table("colleges", sa.column("name", sa.String)),
        [{"name": name} for name in UNIVERSITIES],
    )


def downgrade() -> None:
    op.drop_table("colleges")
