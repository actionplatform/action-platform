"""host_response and host_budget: the validators and the quota of the code-host API; app: when a webhook last arrived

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
    bind = op.get_bind()
    tables = sa.inspect(bind).get_table_names()
    columns = {c["name"] for c in sa.inspect(bind).get_columns("app")}

    if "last_webhook_at" not in columns:
        with op.batch_alter_table("app") as batch:
            batch.add_column(sa.Column("last_webhook_at", sa.DateTime(), nullable=True))

    if "host_response" not in tables:
        op.create_table(
            "host_response",
            sa.Column("app_id", sa.String(length=36), nullable=False),
            sa.Column("key", sa.String(length=255), nullable=False),
            sa.Column("etag", sa.Text(), nullable=True),
            sa.Column("last_modified", sa.Text(), nullable=True),
            sa.Column("body", sa.Text(), nullable=False),
            sa.Column(
                "stored_at",
                sa.DateTime(),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.ForeignKeyConstraint(["app_id"], ["app.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("app_id", "key"),
        )

    if "host_budget" not in tables:
        op.create_table(
            "host_budget",
            sa.Column("host_key", sa.Text(), nullable=False),
            sa.Column("remaining", sa.Integer(), nullable=True),
            sa.Column("quota", sa.Integer(), nullable=True),
            sa.Column("reset_at", sa.DateTime(), nullable=True),
            sa.Column(
                "observed_at",
                sa.DateTime(),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.PrimaryKeyConstraint("host_key"),
        )


def downgrade() -> None:
    op.drop_table("host_budget")
    op.drop_table("host_response")

    with op.batch_alter_table("app") as batch:
        batch.drop_column("last_webhook_at")
