"""app_adoption.type and .change: the project type the app's platform.toml declares, and whether its open pull request installs the platform or updates its settings

Revision ID: 0047
Revises: 0046
"""

import sqlalchemy as sa
from alembic import op

revision = "0047"
down_revision = "0046"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("app_adoption")}

    with op.batch_alter_table("app_adoption") as batch:
        if "type" not in columns:
            batch.add_column(sa.Column("type", sa.String(length=255), nullable=True))

        if "change" not in columns:
            batch.add_column(sa.Column("change", sa.String(length=255), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("app_adoption") as batch:
        batch.drop_column("change")
        batch.drop_column("type")
