"""audit_event: who invited, removed, imported or changed a team or the default protection in an organization

Revision ID: 0062
Revises: 0061
"""

import sqlalchemy as sa
from alembic import op

revision = "0062"
down_revision = "0061"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "audit_event" in sa.inspect(op.get_bind()).get_table_names():
        return

    key = sa.String(length=36)
    op.create_table(
        "audit_event",
        sa.Column("id", key, nullable=False),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("kind", sa.String(255), nullable=False),
        sa.Column("actor_id", key, nullable=True),
        sa.Column("actor", sa.Text(), nullable=True),
        sa.Column("subject", sa.Text(), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organization.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_event_org_at", "audit_event", ["organization_id", "at"])


def downgrade() -> None:
    op.drop_index("ix_audit_event_org_at", table_name="audit_event")
    op.drop_table("audit_event")
