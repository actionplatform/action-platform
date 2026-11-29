"""vulnerability_finding.fix_engines: the `engines` the registry publishes for the fixed version

Revision ID: 0042
Revises: 0041
"""

import sqlalchemy as sa
from alembic import op

revision = "0042"
down_revision = "0041"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {
        c["name"]
        for c in sa.inspect(op.get_bind()).get_columns("vulnerability_finding")
    }

    if "fix_engines" not in columns:
        with op.batch_alter_table("vulnerability_finding") as batch:
            batch.add_column(sa.Column("fix_engines", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("vulnerability_finding") as batch:
        batch.drop_column("fix_engines")
