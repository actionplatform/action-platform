"""organization_slug_alias: the slugs an organization used to have, still resolving to it

Revision ID: 0035
Revises: 0034
"""

import sqlalchemy as sa
from alembic import op

revision = "0035"
down_revision = "0034"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "organization_slug_alias" in sa.inspect(op.get_bind()).get_table_names():
        return

    op.create_table(
        "organization_slug_alias",
        sa.Column("slug", sa.String(length=255), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organization.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("slug"),
    )
    op.create_index(
        "ix_organization_slug_alias_org", "organization_slug_alias", ["organization_id"]
    )


def downgrade() -> None:
    op.drop_index(
        "ix_organization_slug_alias_org", table_name="organization_slug_alias"
    )
    op.drop_table("organization_slug_alias")
