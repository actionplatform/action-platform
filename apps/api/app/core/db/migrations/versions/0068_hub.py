"""hub_item, hub_blob, hub_version, hub_install: the hub's catalog, content and installs, in the hub schema on PostgreSQL

Revision ID: 0068
Revises: 0067
"""

import sqlalchemy as sa
from alembic import op

revision = "0068"
down_revision = "0067"
branch_labels = None
depends_on = None

SCHEMA = "hub"
TABLES = ("hub_install", "hub_version", "hub_blob", "hub_item")


def _schema() -> str | None:
    return SCHEMA if op.get_bind().dialect.name == "postgresql" else None


def _created(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(), nullable=False, server_default=sa.func.now())


def upgrade() -> None:
    schema = _schema()

    if schema is not None:
        op.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")

    if sa.inspect(op.get_bind()).has_table("hub_item", schema=schema):
        return

    key = sa.String(length=36)
    short = sa.String(length=255)
    digest = sa.String(length=64)
    prefix = f"{schema}." if schema else ""

    op.create_table(
        "hub_item",
        sa.Column("id", key, nullable=False),
        sa.Column("organization_id", key, nullable=False),
        sa.Column("project_id", key, nullable=True),
        sa.Column("app_id", key, nullable=True),
        sa.Column("owner_id", key, nullable=False),
        sa.Column("scope", short, nullable=False),
        sa.Column("kind", short, nullable=False),
        sa.Column("slug", short, nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("tags", sa.Text(), nullable=False),
        sa.Column("created_by", key, nullable=True),
        _created("created_at"),
        sa.Column("archived_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint(
            "(scope = 'organization' AND project_id IS NULL AND app_id IS NULL)"
            " OR (scope = 'project' AND project_id IS NOT NULL AND app_id IS NULL)"
            " OR (scope = 'app' AND project_id IS NOT NULL AND app_id IS NOT NULL)",
            name="ck_hub_item_scope",
        ),
        sa.CheckConstraint(
            "owner_id = COALESCE(app_id, project_id, organization_id)",
            name="ck_hub_item_owner",
        ),
        sa.UniqueConstraint(
            "organization_id", "scope", "owner_id", "kind", "slug", name="uq_hub_item"
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organization.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["app_id"], ["app.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )

    for name, column in (
        ("ix_hub_item_project", "project_id"),
        ("ix_hub_item_app", "app_id"),
    ):
        op.create_index(name, "hub_item", [column], schema=schema)

    op.create_table(
        "hub_blob",
        sa.Column("sha256", digest, nullable=False),
        sa.Column("size", sa.BigInteger(), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.PrimaryKeyConstraint("sha256"),
        schema=schema,
    )
    op.create_table(
        "hub_version",
        sa.Column("id", key, nullable=False),
        sa.Column("item_id", key, nullable=False),
        sa.Column("version", short, nullable=False),
        sa.Column("changelog", sa.Text(), nullable=False),
        sa.Column("targets", sa.Text(), nullable=False),
        sa.Column("manifest", sa.Text(), nullable=False),
        sa.Column("blob_sha256", digest, nullable=False),
        sa.Column("size", sa.BigInteger(), nullable=False),
        sa.Column("quality_score", sa.Integer(), nullable=True),
        sa.Column("quality_report", sa.Text(), nullable=False),
        sa.Column("ruleset_version", short, nullable=True),
        sa.Column("created_by", key, nullable=True),
        _created("created_at"),
        sa.Column("yanked_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("item_id", "version", name="uq_hub_version"),
        sa.ForeignKeyConstraint(
            ["item_id"], [f"{prefix}hub_item.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["blob_sha256"], [f"{prefix}hub_blob.sha256"]),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index(
        "ix_hub_version_blob", "hub_version", ["blob_sha256"], schema=schema
    )
    op.create_table(
        "hub_install",
        sa.Column("id", key, nullable=False),
        sa.Column("item_version_id", key, nullable=False),
        sa.Column("target", short, nullable=False),
        sa.Column("installed_by", key, nullable=True),
        _created("installed_at"),
        sa.ForeignKeyConstraint(
            ["item_version_id"], [f"{prefix}hub_version.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index(
        "ix_hub_install_version", "hub_install", ["item_version_id"], schema=schema
    )


def downgrade() -> None:
    schema = _schema()

    for table in TABLES:
        op.drop_table(table, schema=schema)

    if schema is not None:
        op.execute(f"DROP SCHEMA IF EXISTS {schema}")
