"""app_service, secret_connection, secret, secret_scope, secret_access_log: the services an app enabled and the secrets catalog, in the services schema on PostgreSQL

Revision ID: 0070
Revises: 0069
"""

import sqlalchemy as sa
from alembic import op

revision = "0070"
down_revision = "0069"
branch_labels = None
depends_on = None

SCHEMA = "services"
TABLES = (
    "secret_access_log",
    "secret_scope",
    "secret",
    "secret_connection",
    "app_service",
)


def _schema() -> str | None:
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def _created(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(), nullable=False, server_default=sa.func.now())


def _organization() -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["organization_id"], ["organization.id"], ondelete="CASCADE"
    )


def _app() -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(["app_id"], ["app.id"], ondelete="CASCADE")


def upgrade() -> None:
    schema = _schema()

    if schema is not None:
        op.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")

    if sa.inspect(op.get_bind()).has_table("app_service", schema=schema):
        return

    key = sa.String(length=36)
    short = sa.String(length=255)
    prefix = f"{schema}." if schema else ""

    op.create_table(
        "app_service",
        sa.Column("id", key, nullable=False),
        sa.Column("app_id", key, nullable=False),
        sa.Column("kind", short, nullable=False),
        sa.Column("provider", short, nullable=False),
        sa.Column("enabled_by", key, nullable=True),
        _created("created_at"),
        sa.UniqueConstraint("app_id", "kind", name="uq_app_service_kind"),
        _app(),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index("ix_app_service_app", "app_service", ["app_id"], schema=schema)
    op.create_table(
        "secret_connection",
        sa.Column("id", key, nullable=False),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("plugin", short, nullable=False),
        sa.Column("name", short, nullable=False),
        sa.Column("account", short, nullable=False),
        sa.Column("region", short, nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("options", sa.Text(), nullable=False),
        sa.Column(
            "is_default", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column("state", short, nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column("checked_at", sa.DateTime(), nullable=True),
        sa.Column("created_by", key, nullable=True),
        _created("created_at"),
        _created("updated_at"),
        _organization(),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index(
        "ix_secret_connection_organization",
        "secret_connection",
        ["organization_id"],
        schema=schema,
    )
    op.create_table(
        "secret",
        sa.Column("id", key, nullable=False),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("app_id", key, nullable=False),
        sa.Column("name", short, nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_by", key, nullable=True),
        sa.Column("updated_by", key, nullable=True),
        _created("created_at"),
        _created("updated_at"),
        _organization(),
        _app(),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )

    for name, column in (
        ("ix_secret_app", "app_id"),
        ("ix_secret_organization", "organization_id"),
    ):
        op.create_index(name, "secret", [column], schema=schema)

    op.create_table(
        "secret_scope",
        sa.Column("id", key, nullable=False),
        sa.Column("secret_id", key, nullable=False),
        sa.Column("app_id", key, nullable=False),
        sa.Column("name", short, nullable=False),
        sa.Column("scope", short, nullable=False),
        sa.Column("state", short, nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("connection_id", key, nullable=True),
        sa.Column("error", sa.Text(), nullable=False),
        _created("updated_at"),
        sa.UniqueConstraint("app_id", "name", "scope", name="uq_secret_scope_name"),
        sa.ForeignKeyConstraint(
            ["secret_id"], [f"{prefix}secret.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["connection_id"], [f"{prefix}secret_connection.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index(
        "ix_secret_scope_secret", "secret_scope", ["secret_id"], schema=schema
    )
    op.create_table(
        "secret_access_log",
        sa.Column("id", key, nullable=False),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("app_id", key, nullable=False),
        sa.Column("secret_id", key, nullable=True),
        sa.Column("name", short, nullable=False),
        sa.Column("scope", short, nullable=False),
        sa.Column("action", short, nullable=False),
        sa.Column("outcome", short, nullable=False),
        sa.Column("version", sa.Integer(), nullable=True),
        sa.Column("actor_id", key, nullable=True),
        sa.Column("detail", sa.Text(), nullable=False),
        _created("created_at"),
        _organization(),
        _app(),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index(
        "ix_secret_access_log_app",
        "secret_access_log",
        ["app_id", "created_at"],
        schema=schema,
    )


def downgrade() -> None:
    schema = _schema()

    for table in TABLES:
        op.drop_table(table, schema=schema)

    if schema is not None:
        op.execute(f"DROP SCHEMA IF EXISTS {schema}")
