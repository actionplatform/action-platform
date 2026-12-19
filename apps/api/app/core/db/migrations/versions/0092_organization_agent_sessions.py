"""agent_session without an app: app_id and project_id nullable on agent_session and agent_session_event, and agent_session.repository, so a session belongs to its organization alone

Revision ID: 0092
Revises: 0091
"""

import sqlalchemy as sa
from alembic import op

revision = "0092"
down_revision = "0091"
branch_labels = None
depends_on = None

SCHEMA = "agents"
KEY = sa.String(length=36)


def _schema() -> str | None:
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def upgrade() -> None:
    schema = _schema()
    inspector = sa.inspect(op.get_bind())
    columns = {c["name"] for c in inspector.get_columns("agent_session", schema=schema)}

    with op.batch_alter_table("agent_session", schema=schema) as batch:
        batch.alter_column("project_id", existing_type=KEY, nullable=True)
        batch.alter_column("app_id", existing_type=KEY, nullable=True)

        if "repository" not in columns:
            batch.add_column(
                sa.Column("repository", sa.String(length=255), nullable=True)
            )

    with op.batch_alter_table("agent_session_event", schema=schema) as batch:
        batch.alter_column("app_id", existing_type=KEY, nullable=True)

    op.create_index(
        "ix_agent_session_organization_created",
        "agent_session",
        ["organization_id", "created_at"],
        schema=schema,
        if_not_exists=True,
    )


def downgrade() -> None:
    schema = _schema()
    prefix = f"{schema}." if schema else ""
    op.drop_index(
        "ix_agent_session_organization_created", "agent_session", schema=schema
    )
    op.execute(f"DELETE FROM {prefix}agent_session WHERE app_id IS NULL")

    with op.batch_alter_table("agent_session_event", schema=schema) as batch:
        batch.alter_column("app_id", existing_type=KEY, nullable=False)

    with op.batch_alter_table("agent_session", schema=schema) as batch:
        batch.drop_column("repository")
        batch.alter_column("app_id", existing_type=KEY, nullable=False)
        batch.alter_column("project_id", existing_type=KEY, nullable=False)
