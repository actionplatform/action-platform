"""ai_result: every AI task result, kept with its input digest, prompt version and model so the same input is not paid for twice

Revision ID: 0044
Revises: 0043
"""

import sqlalchemy as sa
from alembic import op

revision = "0044"
down_revision = "0043"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "ai_result" in sa.inspect(op.get_bind()).get_table_names():
        return

    op.create_table(
        "ai_result",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("app_id", sa.String(length=36), nullable=True),
        sa.Column("job_id", sa.String(length=36), nullable=True),
        sa.Column("task", sa.String(length=255), nullable=False),
        sa.Column("digest", sa.String(length=255), nullable=False),
        sa.Column("prompt_version", sa.String(length=255), nullable=False),
        sa.Column("provider", sa.String(length=255), nullable=False),
        sa.Column("model", sa.String(length=255), nullable=False),
        sa.Column("output", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("dropped", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("input_tokens", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("created_by", sa.String(length=36), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organization.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ai_result_reuse",
        "ai_result",
        ["organization_id", "task", "digest", "prompt_version", "model"],
    )
    op.create_index("ix_ai_result_job", "ai_result", ["job_id"])


def downgrade() -> None:
    op.drop_index("ix_ai_result_job", table_name="ai_result")
    op.drop_index("ix_ai_result_reuse", table_name="ai_result")
    op.drop_table("ai_result")
