"""ai_settings and ai_usage: each organization's AI opt-in, provider, model, sealed key and token limit, and the tokens spent per month

Revision ID: 0043
Revises: 0042
"""

import sqlalchemy as sa
from alembic import op

revision = "0043"
down_revision = "0042"
branch_labels = None
depends_on = None


def upgrade() -> None:
    tables = sa.inspect(op.get_bind()).get_table_names()

    if "ai_settings" not in tables:
        op.create_table(
            "ai_settings",
            sa.Column("organization_id", sa.String(length=36), nullable=False),
            sa.Column(
                "enabled", sa.Boolean(), nullable=False, server_default=sa.false()
            ),
            sa.Column(
                "provider", sa.String(length=255), nullable=False, server_default="xai"
            ),
            sa.Column(
                "model", sa.String(length=255), nullable=False, server_default=""
            ),
            sa.Column("key_encrypted", sa.Text(), nullable=True),
            sa.Column("key_hint", sa.String(length=255), nullable=True),
            sa.Column(
                "monthly_token_limit",
                sa.BigInteger(),
                nullable=False,
                server_default="0",
            ),
            sa.Column("updated_by", sa.Text(), nullable=True),
            sa.Column(
                "updated_at",
                sa.DateTime(),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.ForeignKeyConstraint(
                ["organization_id"], ["organization.id"], ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("organization_id"),
        )

    if "ai_usage" not in tables:
        op.create_table(
            "ai_usage",
            sa.Column("organization_id", sa.String(length=36), nullable=False),
            sa.Column("month", sa.String(length=255), nullable=False),
            sa.Column(
                "input_tokens", sa.BigInteger(), nullable=False, server_default="0"
            ),
            sa.Column(
                "output_tokens", sa.BigInteger(), nullable=False, server_default="0"
            ),
            sa.Column("calls", sa.BigInteger(), nullable=False, server_default="0"),
            sa.ForeignKeyConstraint(
                ["organization_id"], ["organization.id"], ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("organization_id", "month"),
        )


def downgrade() -> None:
    op.drop_table("ai_usage")
    op.drop_table("ai_settings")
