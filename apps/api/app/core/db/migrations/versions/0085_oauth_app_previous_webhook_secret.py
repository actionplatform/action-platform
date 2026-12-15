"""oauth_app: the sealed webhook secret a rotation replaced and when, so deliveries signed with it still verify for a while

Revision ID: 0085
Revises: 0084
"""

import sqlalchemy as sa
from alembic import op

revision = "0085"
down_revision = "0084"
branch_labels = None
depends_on = None

TABLE = "oauth_app"
COLUMNS = (
    ("previous_webhook_secret_encrypted", sa.Text()),
    ("webhook_secret_rotated_at", sa.DateTime()),
)


def _present() -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(TABLE)}


def upgrade() -> None:
    present = _present()
    missing = [(name, kind) for name, kind in COLUMNS if name not in present]

    if missing:
        with op.batch_alter_table(TABLE) as batch:
            for name, kind in missing:
                batch.add_column(sa.Column(name, kind, nullable=True))


def downgrade() -> None:
    present = _present()
    found = [name for name, _ in COLUMNS if name in present]

    if found:
        with op.batch_alter_table(TABLE) as batch:
            for name in found:
                batch.drop_column(name)
