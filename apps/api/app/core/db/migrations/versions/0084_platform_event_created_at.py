"""platform_event: an index on created_at so the retention sweep deletes old events without a scan; built CONCURRENTLY on PostgreSQL

Revision ID: 0084
Revises: 0083
"""

from typing import Any

import sqlalchemy as sa
from alembic import op

revision = "0084"
down_revision = "0083"
branch_labels = None
depends_on = None

SCHEMA = "events"
TABLE = "platform_event"
INDEX = "ix_platform_event_created_at"


def _schema() -> str | None:
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def _present(schema: str | None) -> set[str | None]:
    return {
        ix["name"] for ix in sa.inspect(op.get_bind()).get_indexes(TABLE, schema=schema)
    }


def _online() -> dict[str, Any]:
    if op.get_bind().dialect.name == "postgresql":
        return {"postgresql_concurrently": True}

    return {}


def upgrade() -> None:
    schema = _schema()

    with op.get_context().autocommit_block():
        if INDEX not in _present(schema):
            op.create_index(INDEX, TABLE, ["created_at"], schema=schema, **_online())


def downgrade() -> None:
    schema = _schema()

    with op.get_context().autocommit_block():
        if INDEX in _present(schema):
            op.drop_index(INDEX, table_name=TABLE, schema=schema, **_online())
