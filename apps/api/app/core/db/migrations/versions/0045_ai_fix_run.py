"""ai_fix_run: each Fix with AI run, how it ended, the pull request it opened and its transcript

Revision ID: 0045
Revises: 0044
"""

import sqlalchemy as sa
from alembic import op

revision = "0045"
down_revision = "0044"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "ai_fix_run" in sa.inspect(op.get_bind()).get_table_names():
        return

    text = sa.String(length=255)
    op.create_table(
        "ai_fix_run",
        sa.Column("job_id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("app_id", sa.String(length=36), nullable=False),
        sa.Column("kind", text, nullable=False),
        sa.Column("status", text, nullable=False, server_default="queued"),
        sa.Column("user_id", sa.String(length=36), nullable=True),
        sa.Column("base", text, nullable=False, server_default=""),
        sa.Column("branch", text, nullable=False, server_default=""),
        sa.Column("isolation", text, nullable=False, server_default=""),
        sa.Column(
            "cancel_requested", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("tests", sa.Text(), nullable=True),
        sa.Column("transcript", sa.Text(), nullable=True),
        sa.Column("provider", text, nullable=False, server_default=""),
        sa.Column("model", text, nullable=False, server_default=""),
        sa.Column("steps", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("input_tokens", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("pr_number", sa.Integer(), nullable=True),
        sa.Column("pr_url", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organization.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("job_id"),
    )
    op.create_index("ix_ai_fix_run_app_created", "ai_fix_run", ["app_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_ai_fix_run_app_created", table_name="ai_fix_run")
    op.drop_table("ai_fix_run")
