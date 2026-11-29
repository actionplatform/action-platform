"""change_run: each application of an app's pending changes to its repository, automatic or step by step; organization_setting.change_flow: the organization's default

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

    if "change_flow" not in settings:
        op.add_column(
            "organization_setting",
            sa.Column(
                "change_flow", sa.String(255), nullable=False, server_default="manual"
            ),
        )

    if "change_run" in inspector.get_table_names():
        return

    key = sa.String(length=36)
    text = sa.String(length=255)
    op.create_table(
        "change_run",
        sa.Column("id", key, nullable=False),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("app_id", key, nullable=False),
        sa.Column("user_id", key, nullable=True),
        sa.Column("mode", text, nullable=False),
        sa.Column("status", text, nullable=False, server_default="queued"),
        sa.Column("active_key", text, nullable=True),
        sa.Column("overlay", text, nullable=True),
        sa.Column("title", sa.Text(), nullable=False, server_default=""),
        sa.Column("files", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("base", text, nullable=False, server_default=""),
        sa.Column("branch", text, nullable=False, server_default=""),
        sa.Column("head_sha", text, nullable=False, server_default=""),
        sa.Column("merge_sha", text, nullable=False, server_default=""),
        sa.Column("issue_number", sa.Integer(), nullable=True),
        sa.Column("issue_url", sa.Text(), nullable=True),
        sa.Column("pr_number", sa.Integer(), nullable=True),
        sa.Column("pr_url", sa.Text(), nullable=True),
        sa.Column("release", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("scope", text, nullable=True),
        sa.Column("release_job_id", key, nullable=True),
        sa.Column("release_tag", text, nullable=True),
        sa.Column("deploy_job_id", key, nullable=True),
        sa.Column("waiting_since", sa.DateTime(), nullable=True),
        sa.Column("next_check_at", sa.DateTime(), nullable=True),
        sa.Column("events", sa.Text(), nullable=False, server_default="[]"),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organization.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_change_run_app_created", "change_run", ["app_id", "created_at"])
    op.create_index("uq_change_run_active", "change_run", ["active_key"], unique=True)
    op.create_index("ix_change_run_waiting", "change_run", ["status", "next_check_at"])


def downgrade() -> None:
    op.drop_index("ix_change_run_waiting", table_name="change_run")
    op.drop_index("uq_change_run_active", table_name="change_run")
    op.drop_index("ix_change_run_app_created", table_name="change_run")
    op.drop_table("change_run")

    with op.batch_alter_table("organization_setting") as batch:
        batch.drop_column("change_flow")
