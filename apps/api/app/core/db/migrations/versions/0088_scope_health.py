"""scope.health_url and scope_health: the URL a scope's health is probed at and the latest result of the probe

Revision ID: 0088
Revises: 0087
"""

import sqlalchemy as sa
from alembic import op

revision = "0088"
down_revision = "0087"
branch_labels = None
depends_on = None


def _columns(table: str) -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    if "health_url" not in _columns("scope"):
        with op.batch_alter_table("scope") as batch:
            batch.add_column(sa.Column("health_url", sa.Text(), nullable=True))

    if sa.inspect(op.get_bind()).has_table("scope_health"):
        return

    op.create_table(
        "scope_health",
        sa.Column("scope_id", sa.String(length=36), nullable=False),
        sa.Column("state", sa.String(length=255), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column("checked_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["scope_id"], ["scope.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("scope_id"),
    )


def downgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("scope_health"):
        op.drop_table("scope_health")

    if "health_url" in _columns("scope"):
        with op.batch_alter_table("scope") as batch:
            batch.drop_column("health_url")
