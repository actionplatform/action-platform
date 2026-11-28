"""vulnerability, vulnerability_finding, security_scan, accepted_risk: known vulnerabilities in the apps' dependencies

Revision ID: 0038
Revises: 0037
"""

import sqlalchemy as sa
from alembic import op

revision = "0038"
down_revision = "0037"
branch_labels = None
depends_on = None


def upgrade() -> None:
    tables = sa.inspect(op.get_bind()).get_table_names()

    if "vulnerability" not in tables:
        op.create_table(
            "vulnerability",
            sa.Column("id", sa.String(length=255), nullable=False),
            sa.Column("modified", sa.String(length=255), nullable=True),
            sa.Column("data", sa.Text(), nullable=False),
            sa.Column(
                "fetched_at",
                sa.DateTime(),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.PrimaryKeyConstraint("id"),
        )

    if "vulnerability_finding" not in tables:
        op.create_table(
            "vulnerability_finding",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("app_id", sa.String(length=36), nullable=False),
            sa.Column("ref_kind", sa.String(length=255), nullable=False),
            sa.Column("ref_name", sa.String(length=255), nullable=False),
            sa.Column("ref", sa.String(length=255), nullable=False),
            sa.Column("version", sa.String(length=255), nullable=True),
            sa.Column("ecosystem", sa.String(length=255), nullable=False),
            sa.Column("package", sa.String(length=255), nullable=False),
            sa.Column("package_version", sa.String(length=255), nullable=False),
            sa.Column("manifest", sa.Text(), nullable=False, server_default=""),
            sa.Column("direct", sa.Boolean(), nullable=True),
            sa.Column("dep_path", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("vuln_id", sa.String(length=255), nullable=False),
            sa.Column("osv_id", sa.String(length=255), nullable=False),
            sa.Column("aliases", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("summary", sa.Text(), nullable=False, server_default=""),
            sa.Column("severity", sa.String(length=255), nullable=False),
            sa.Column("score", sa.Float(), nullable=True),
            sa.Column("fix", sa.String(length=255), nullable=True),
            sa.Column("references", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("first_seen_at", sa.DateTime(), nullable=False),
            sa.Column("last_seen_at", sa.DateTime(), nullable=False),
            sa.Column("fixed_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["app_id"], ["app.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "app_id",
                "ref_kind",
                "ref_name",
                "ecosystem",
                "package",
                "package_version",
                "vuln_id",
                name="uq_vulnerability_finding",
            ),
        )
        op.create_index(
            "ix_vulnerability_finding_app_fixed",
            "vulnerability_finding",
            ["app_id", "fixed_at"],
        )

    if "security_scan" not in tables:
        op.create_table(
            "security_scan",
            sa.Column("app_id", sa.String(length=36), nullable=False),
            sa.Column("scanned_at", sa.DateTime(), nullable=False),
            sa.Column("refs", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("lockfiles", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("error", sa.Text(), nullable=True),
            sa.ForeignKeyConstraint(["app_id"], ["app.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("app_id"),
        )

    if "accepted_risk" not in tables:
        op.create_table(
            "accepted_risk",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("project_id", sa.String(length=36), nullable=False),
            sa.Column("app_id", sa.String(length=36), nullable=True),
            sa.Column("vuln_id", sa.String(length=255), nullable=False),
            sa.Column("reason", sa.Text(), nullable=False),
            sa.Column("until", sa.DateTime(), nullable=True),
            sa.Column("by", sa.Text(), nullable=True),
            sa.Column("by_user_id", sa.String(length=36), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["app_id"], ["app.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_accepted_risk_project_vuln", "accepted_risk", ["project_id", "vuln_id"]
        )


def downgrade() -> None:
    op.drop_table("accepted_risk")
    op.drop_table("security_scan")
    op.drop_table("vulnerability_finding")
    op.drop_table("vulnerability")
