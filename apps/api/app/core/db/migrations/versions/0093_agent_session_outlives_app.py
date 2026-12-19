"""agent_session and agent_session_event keep app_id without a foreign key, so removing an app leaves its sessions in place

Revision ID: 0093
Revises: 0092
"""

import sqlalchemy as sa
from alembic import op

revision = "0093"
down_revision = "0092"
branch_labels = None
depends_on = None

SCHEMA = "agents"
TABLES = ("agent_session", "agent_session_event")
CONVENTION = {"fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"}


def _schema() -> str | None:
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def _app_key(table: str, schema: str | None) -> str | None:
    inspector = sa.inspect(op.get_bind())

    for key in inspector.get_foreign_keys(table, schema=schema):
        if key["referred_table"] == "app" and key["constrained_columns"] == ["app_id"]:
            return key["name"] or f"fk_{table}_app_id_app"

    return None


def upgrade() -> None:
    schema = _schema()

    for table in TABLES:
        name = _app_key(table, schema)

        if name is None:
            continue

        with op.batch_alter_table(
            table, schema=schema, naming_convention=CONVENTION
        ) as batch:
            batch.drop_constraint(name, type_="foreignkey")


def downgrade() -> None:
    schema = _schema()
    prefix = f"{schema}." if schema else ""

    for table in TABLES:
        op.execute(
            f"DELETE FROM {prefix}{table} WHERE app_id IS NOT NULL "
            "AND app_id NOT IN (SELECT id FROM app)"
        )

        with op.batch_alter_table(table, schema=schema) as batch:
            batch.create_foreign_key(
                f"fk_{table}_app_id_app",
                "app",
                ["app_id"],
                ["id"],
                ondelete="CASCADE",
            )
