"""plugin_check: the last answer of a plugin's connection check, per organization

Revision ID: 0039
Revises: 0038
"""

import sqlalchemy as sa
from alembic import op

revision = "0039"
down_revision = "0038"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "plugin_check" in sa.inspect(op.get_bind()).get_table_names():
        return

    op.create_table(
        "plugin_check",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("plugin", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=255), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False, server_default=""),
        sa.Column("facts", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("checked_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organization.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("organization_id", "plugin"),
    )


def downgrade() -> None:
    op.drop_table("plugin_check")
