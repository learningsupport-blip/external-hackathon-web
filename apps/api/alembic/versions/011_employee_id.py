"""Staff employee IDs.

Revision ID: 011_employee_id
Revises: 010_in_review
"""

import sqlalchemy as sa
from alembic import op

revision = "011_employee_id"
down_revision = "010_in_review"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("employee_id", sa.String(32)))
    op.create_unique_constraint("uq_users_employee_id", "users", ["employee_id"])


def downgrade() -> None:
    op.drop_constraint("uq_users_employee_id", "users", type_="unique")
    op.drop_column("users", "employee_id")
