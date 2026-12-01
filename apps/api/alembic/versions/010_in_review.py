"""Allow a hackathon to wait for approval.

Revision ID: 010_in_review
Revises: 009_extra_notifications
"""

from alembic import op

revision = "010_in_review"
down_revision = "009_extra_notifications"
branch_labels = None
depends_on = None

LIFECYCLES = "('draft','in_review','published','postponed','cancelled','archived','completed')"
PREVIOUS = "('draft','published','postponed','cancelled','archived','completed')"


def upgrade() -> None:
    op.drop_constraint("ck_hackathons_lifecycle", "hackathons", type_="check")
    op.create_check_constraint("ck_hackathons_lifecycle", "hackathons", f"lifecycle in {LIFECYCLES}")


def downgrade() -> None:
    op.execute("update hackathons set lifecycle = 'draft' where lifecycle = 'in_review'")
    op.drop_constraint("ck_hackathons_lifecycle", "hackathons", type_="check")
    op.create_check_constraint("ck_hackathons_lifecycle", "hackathons", f"lifecycle in {PREVIOUS}")
