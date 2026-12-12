"""runtime_token.expires_at and secret_policy: an optional expiry on each runtime token and an organization's maximum lifetime for them

Revision ID: 0073
Revises: 0072
"""

import sqlalchemy as sa
from alembic import op

revision = "0073"
down_revision = "0072"
branch_labels = None
depends_on = None

SCHEMA = "services"


def _schema() -> str | None:
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def upgrade() -> None:
    schema = _schema()
    inspector = sa.inspect(op.get_bind())
    columns = {c["name"] for c in inspector.get_columns("runtime_token", schema=schema)}

    if "expires_at" not in columns:
        with op.batch_alter_table("runtime_token", schema=schema) as batch:
            batch.add_column(sa.Column("expires_at", sa.DateTime(), nullable=True))

    if inspector.has_table("secret_policy", schema=schema):
        return

    op.create_table(
        "secret_policy",
        sa.Column("organization_id", sa.String(length=36), nullable=False),
        sa.Column("runtime_token_max_days", sa.Integer(), nullable=True),
        sa.Column("updated_by", sa.String(length=36), nullable=True),
        sa.Column(
            "updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organization.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("organization_id"),
        schema=schema,
    )


def downgrade() -> None:
    schema = _schema()
    op.drop_table("secret_policy", schema=schema)

    with op.batch_alter_table("runtime_token", schema=schema) as batch:
        batch.drop_column("expires_at")
