"""aws_legacy_prefix: the scopes whose AWS resources were made under `ap-<org>-<project>-<app>`, from their shipped aws/lambda and aws/amplify deployments

Revision ID: 0055
Revises: 0054
"""

import sqlalchemy as sa
from alembic import op

from action_platform.core.naming import aws_prefix

revision = "0055"
down_revision = "0054"
branch_labels = None
depends_on = None

KINDS = ("aws/lambda", "aws/amplify")
SHIPPED = ("success", "verified", "unverified")

deployment = sa.table(
    "deployment",
    sa.column("app_id"),
    sa.column("kind"),
    sa.column("stage"),
    sa.column("status"),
)
app = sa.table("app", sa.column("id"), sa.column("project_id"), sa.column("name"))
project = sa.table(
    "project", sa.column("id"), sa.column("organization_id"), sa.column("slug")
)
organization = sa.table("organization", sa.column("id"), sa.column("slug"))


def shipped_scopes() -> sa.Select:
    return (
        sa.select(
            deployment.c.app_id,
            deployment.c.stage,
            organization.c.slug,
            project.c.slug,
            app.c.name,
        )
        .distinct()
        .join(app, app.c.id == deployment.c.app_id)
        .join(project, project.c.id == app.c.project_id)
        .join(organization, organization.c.id == project.c.organization_id)
        .where(
            deployment.c.kind.in_(KINDS),
            deployment.c.status.in_(SHIPPED),
            deployment.c.stage.is_not(None),
            deployment.c.stage != "",
        )
    )


def upgrade() -> None:
    bind = op.get_bind()

    if sa.inspect(bind).has_table("aws_legacy_prefix"):
        return

    table = op.create_table(
        "aws_legacy_prefix",
        sa.Column("app_id", sa.String(length=36), nullable=False),
        sa.Column("stage", sa.String(length=255), nullable=False),
        sa.Column("prefix", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(["app_id"], ["app.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("app_id", "stage"),
    )
    rows = [
        {
            "app_id": app_id,
            "stage": stage,
            "prefix": aws_prefix(organization_slug, project_slug, app_name),
        }
        for app_id, stage, organization_slug, project_slug, app_name in bind.execute(
            shipped_scopes()
        )
    ]

    if rows:
        op.bulk_insert(table, rows)


def downgrade() -> None:
    op.drop_table("aws_legacy_prefix")
