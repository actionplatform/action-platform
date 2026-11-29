"""Fix with AI CI mode: the organization's mode, and a run that waits on the app's CI across jobs

Revision ID: 0048
Revises: 0047
"""

import sqlalchemy as sa
from alembic import op

revision = "0048"
down_revision = "0047"
branch_labels = None
depends_on = None

RUN_COLUMNS = (
    (
        "mode",
        lambda: sa.Column(
            "mode", sa.String(255), nullable=False, server_default="sandbox"
        ),
    ),
    (
        "target",
        lambda: sa.Column("target", sa.String(255), nullable=False, server_default=""),
    ),
    ("active_key", lambda: sa.Column("active_key", sa.String(255), nullable=True)),
    ("brief", lambda: sa.Column("brief", sa.Text(), nullable=True)),
    (
        "base_sha",
        lambda: sa.Column(
            "base_sha", sa.String(255), nullable=False, server_default=""
        ),
    ),
    (
        "head_sha",
        lambda: sa.Column(
            "head_sha", sa.String(255), nullable=False, server_default=""
        ),
    ),
    (
        "attempt",
        lambda: sa.Column("attempt", sa.Integer(), nullable=False, server_default="0"),
    ),
    ("issue_number", lambda: sa.Column("issue_number", sa.Integer(), nullable=True)),
    ("issue_url", lambda: sa.Column("issue_url", sa.Text(), nullable=True)),
    ("waiting_since", lambda: sa.Column("waiting_since", sa.DateTime(), nullable=True)),
    ("next_check_at", lambda: sa.Column("next_check_at", sa.DateTime(), nullable=True)),
    ("events", lambda: sa.Column("events", sa.Text(), nullable=True)),
)


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    settings = {c["name"] for c in inspector.get_columns("ai_settings")}

    if "mode" not in settings:
        op.add_column(
            "ai_settings",
            sa.Column("mode", sa.String(255), nullable=False, server_default="ci"),
        )

    runs = {c["name"] for c in inspector.get_columns("ai_fix_run")}

    for name, column in RUN_COLUMNS:
        if name not in runs:
            op.add_column("ai_fix_run", column())

    indexes = {i["name"] for i in inspector.get_indexes("ai_fix_run")}

    if "uq_ai_fix_run_active" not in indexes:
        op.create_index(
            "uq_ai_fix_run_active", "ai_fix_run", ["active_key"], unique=True
        )

    if "ix_ai_fix_run_waiting" not in indexes:
        op.create_index(
            "ix_ai_fix_run_waiting", "ai_fix_run", ["status", "next_check_at"]
        )


def downgrade() -> None:
    op.drop_index("ix_ai_fix_run_waiting", table_name="ai_fix_run")
    op.drop_index("uq_ai_fix_run_active", table_name="ai_fix_run")

    for name, _ in reversed(RUN_COLUMNS):
        op.drop_column("ai_fix_run", name)

    op.drop_column("ai_settings", "mode")
