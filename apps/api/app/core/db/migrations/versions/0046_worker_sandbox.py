"""worker.sandbox: what the Fix with AI sandbox of a worker taking ai_fix can do, reported with its heartbeat

Revision ID: 0046
Revises: 0045
"""

import sqlalchemy as sa
from alembic import op

revision = "0046"
down_revision = "0045"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("worker")}

    if "sandbox" not in columns:
        op.add_column("worker", sa.Column("sandbox", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("worker", "sandbox")
