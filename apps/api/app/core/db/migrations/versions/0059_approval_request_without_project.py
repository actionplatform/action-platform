"""approval_request.project_id nullable: a team membership change belongs to a team, not to a project

Revision ID: 0059
Revises: 0058
"""

import sqlalchemy as sa
from alembic import op

revision = "0059"
down_revision = "0058"
branch_labels = None
depends_on = None

KEY = sa.String(length=36)


def upgrade() -> None:
    with op.batch_alter_table("approval_request") as batch:
        batch.alter_column("project_id", existing_type=KEY, nullable=True)


def downgrade() -> None:
    unbound = "SELECT id FROM approval_request WHERE project_id IS NULL"

    for table in ("approval_decision", "approval_event"):
        op.execute(f"DELETE FROM {table} WHERE request_id IN ({unbound})")

    op.execute("DELETE FROM approval_request WHERE project_id IS NULL")

    with op.batch_alter_table("approval_request") as batch:
        batch.alter_column("project_id", existing_type=KEY, nullable=False)
