"""back_merge: each pull request that brings the stable branch back into develop, and the organization's back-merge mode

Revision ID: 0050
Revises: 0049
"""

import sqlalchemy as sa
from alembic import op

revision = "0050"
down_revision = "0049"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    settings = {c["name"] for c in inspector.get_columns("organization_setting")}

    if "back_merge" not in settings:
        op.add_column(
            "organization_setting",
            sa.Column(
                "back_merge", sa.String(255), nullable=False, server_default="auto"
            ),
        )

    if "back_merge" in inspector.get_table_names():
        return

    text = sa.String(length=255)
    key = sa.String(length=36)
    op.create_table(
        "back_merge",
        sa.Column("id", key, nullable=False),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("app_id", key, nullable=False),
        sa.Column("mode", text, nullable=False, server_default="auto"),
        sa.Column("trigger", text, nullable=False, server_default=""),
        sa.Column("stable", text, nullable=False),
        sa.Column("ref", text, nullable=False),
        sa.Column("branch", text, nullable=False),
        sa.Column("status", text, nullable=False, server_default="waiting"),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("missing", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("pr_number", sa.Integer(), nullable=True),
        sa.Column("pr_url", sa.Text(), nullable=True),
        sa.Column("head_sha", text, nullable=True),
        sa.Column("merge_sha", text, nullable=True),
        sa.Column("user_id", key, nullable=True),
        sa.Column("waiting_since", sa.DateTime(), nullable=True),
        sa.Column("next_check_at", sa.DateTime(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organization.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["app_id"], ["app.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_back_merge_app_created", "back_merge", ["app_id", "created_at"])
    op.create_index("ix_back_merge_due", "back_merge", ["status", "next_check_at"])


def downgrade() -> None:
    op.drop_index("ix_back_merge_due", table_name="back_merge")
    op.drop_index("ix_back_merge_app_created", table_name="back_merge")
    op.drop_table("back_merge")
    op.drop_column("organization_setting", "back_merge")
