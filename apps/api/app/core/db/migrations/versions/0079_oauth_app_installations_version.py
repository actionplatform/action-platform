"""oauth_app.installations_version: moves on with every installation delivery from the GitHub App

Revision ID: 0079
Revises: 0078
"""

import sqlalchemy as sa
from alembic import op

revision = "0079"
down_revision = "0078"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("oauth_app")}

    if "installations_version" in columns:
        return

    with op.batch_alter_table("oauth_app") as batch:
        batch.add_column(
            sa.Column(
                "installations_version",
                sa.Integer(),
                nullable=False,
                server_default="0",
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("oauth_app") as batch:
        batch.drop_column("installations_version")
