"""freeze: windows during which production deploys are held; organization_setting.timezone: the zone freezes and the calendar are read in

Revision ID: 0057
Revises: 0056
"""

import sqlalchemy as sa
from alembic import op

revision = "0057"
down_revision = "0056"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    settings = {c["name"] for c in inspector.get_columns("organization_setting")}

    if "timezone" not in settings:
        op.add_column(
            "organization_setting",
            sa.Column("timezone", sa.String(255), nullable=False, server_default="UTC"),
        )

    if "freeze" in inspector.get_table_names():
        return

    key = sa.String(length=36)
    op.create_table(
        "freeze",
        sa.Column("id", key, nullable=False),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("project_id", key, nullable=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("starts_at", sa.DateTime(), nullable=False),
        sa.Column("ends_at", sa.DateTime(), nullable=False),
        sa.Column("repeat", sa.String(255), nullable=False, server_default="none"),
        sa.Column("criticalities", sa.Text(), nullable=False),
        sa.Column("app_ids", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_by", key, nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organization.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_freeze_organization", "freeze", ["organization_id"])


def downgrade() -> None:
    op.drop_index("ix_freeze_organization", table_name="freeze")
    op.drop_table("freeze")

    with op.batch_alter_table("organization_setting") as batch:
        batch.drop_column("timezone")
