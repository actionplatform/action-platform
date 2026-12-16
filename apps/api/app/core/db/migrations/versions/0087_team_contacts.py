"""team: the on-call contact and the support channel (name and URL) shown on the overview of the apps the team owns

Revision ID: 0087
Revises: 0086
"""

import sqlalchemy as sa
from alembic import op

revision = "0087"
down_revision = "0086"
branch_labels = None
depends_on = None

TABLE = "team"
COLUMNS = ("oncall", "support_name", "support_url")


def _present() -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(TABLE)}


def upgrade() -> None:
    present = _present()
    missing = [name for name in COLUMNS if name not in present]

    if missing:
        with op.batch_alter_table(TABLE) as batch:
            for name in missing:
                batch.add_column(sa.Column(name, sa.Text(), nullable=True))


def downgrade() -> None:
    present = _present()
    found = [name for name in COLUMNS if name in present]

    if found:
        with op.batch_alter_table(TABLE) as batch:
            for name in found:
                batch.drop_column(name)
