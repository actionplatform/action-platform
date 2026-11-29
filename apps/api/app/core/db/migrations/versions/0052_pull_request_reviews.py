"""pull_request.first_commit_at, .first_review_at, .approved and .reviewed_at: the review facts a sync collects from the code host; app.reviews_since: when the platform started collecting them for the app

Revision ID: 0052
Revises: 0051
"""

import sqlalchemy as sa
from alembic import op

revision = "0052"
down_revision = "0051"
branch_labels = None
depends_on = None

PULL_REQUEST = (
    ("first_commit_at", sa.DateTime()),
    ("first_review_at", sa.DateTime()),
    ("approved", sa.Boolean()),
    ("reviewed_at", sa.DateTime()),
)


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    pulls = {c["name"] for c in inspector.get_columns("pull_request")}
    apps = {c["name"] for c in inspector.get_columns("app")}

    with op.batch_alter_table("pull_request") as batch:
        for name, kind in PULL_REQUEST:
            if name not in pulls:
                batch.add_column(sa.Column(name, kind, nullable=True))

    if "reviews_since" not in apps:
        with op.batch_alter_table("app") as batch:
            batch.add_column(
                sa.Column(
                    "reviews_since",
                    sa.DateTime(),
                    nullable=False,
                    server_default=sa.func.now(),
                )
            )


def downgrade() -> None:
    with op.batch_alter_table("app") as batch:
        batch.drop_column("reviews_since")

    with op.batch_alter_table("pull_request") as batch:
        for name, _ in reversed(PULL_REQUEST):
            batch.drop_column(name)
