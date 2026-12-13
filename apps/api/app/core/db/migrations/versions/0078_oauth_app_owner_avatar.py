"""oauth_app.owner_avatar_url, oauth_app.html_url: the GitHub App owner's avatar and the app's page from the manifest conversion

Revision ID: 0078
Revises: 0077
"""

import sqlalchemy as sa
from alembic import op

revision = "0078"
down_revision = "0077"
branch_labels = None
depends_on = None

COLUMNS = ("owner_avatar_url", "html_url")


def upgrade() -> None:
    columns = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("oauth_app")}
    absent = [name for name in COLUMNS if name not in columns]

    if not absent:
        return

    with op.batch_alter_table("oauth_app") as batch:
        for name in absent:
            batch.add_column(sa.Column(name, sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("oauth_app") as batch:
        for name in COLUMNS:
            batch.drop_column(name)
