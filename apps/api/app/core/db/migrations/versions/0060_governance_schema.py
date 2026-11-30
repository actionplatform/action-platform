"""governance: the approval and freeze tables move to the governance schema on PostgreSQL; SQLite and MySQL keep them where they are

Revision ID: 0060
Revises: 0059
"""

import sqlalchemy as sa
from alembic import op

revision = "0060"
down_revision = "0059"
branch_labels = None
depends_on = None

SCHEMA = "governance"
TABLES = (
    "approval_policy_set",
    "approval_policy",
    "approval_request",
    "approval_decision",
    "approval_event",
    "freeze",
)
LOCK_TIMEOUT = "10s"


def _postgres() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def upgrade() -> None:
    if not _postgres():
        return

    op.execute(f"SET LOCAL lock_timeout = '{LOCK_TIMEOUT}'")
    op.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")

    for table in TABLES:
        op.execute(f'ALTER TABLE IF EXISTS "{table}" SET SCHEMA {SCHEMA}')

    op.execute("SET LOCAL lock_timeout TO DEFAULT")


def downgrade() -> None:
    if not _postgres():
        return

    home: str = op.get_bind().execute(sa.select(sa.func.current_schema())).scalar_one()
    op.execute(f"SET LOCAL lock_timeout = '{LOCK_TIMEOUT}'")

    for table in TABLES:
        op.execute(f'ALTER TABLE IF EXISTS {SCHEMA}."{table}" SET SCHEMA "{home}"')

    op.execute(f"DROP SCHEMA IF EXISTS {SCHEMA}")
    op.execute("SET LOCAL lock_timeout TO DEFAULT")
