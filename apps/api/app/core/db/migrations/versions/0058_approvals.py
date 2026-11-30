"""approval_policy_set, approval_policy: which actions wait for an approval and who approves; approval_request, approval_decision, approval_event: the requests, their decisions and their events

Revision ID: 0058
Revises: 0057
"""

import sqlalchemy as sa
from alembic import op

revision = "0058"
down_revision = "0057"
branch_labels = None
depends_on = None

KEY = sa.String(length=36)
SHORT = sa.String(length=255)


def _created(name: str = "created_at") -> sa.Column:
    return sa.Column(name, sa.DateTime(), nullable=False, server_default=sa.func.now())


def upgrade() -> None:
    if "approval_request" in sa.inspect(op.get_bind()).get_table_names():
        return

    op.create_table(
        "approval_policy_set",
        sa.Column("id", KEY, nullable=False),
        sa.Column("organization_id", KEY, nullable=False),
        sa.Column("project_id", KEY, nullable=True),
        sa.Column(
            "email_approvers", sa.Boolean(), nullable=False, server_default=sa.true()
        ),
        sa.Column(
            "no_self_approval", sa.Boolean(), nullable=False, server_default=sa.true()
        ),
        sa.Column("updated_by", KEY, nullable=True),
        _created("updated_at"),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organization.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_approval_policy_set_org",
        "approval_policy_set",
        ["organization_id", "project_id"],
    )
    op.create_table(
        "approval_policy",
        sa.Column("id", KEY, nullable=False),
        sa.Column("set_id", KEY, nullable=False),
        sa.Column("action", SHORT, nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("required", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("roles", sa.Text(), nullable=False),
        sa.Column("member_ids", sa.Text(), nullable=False),
        sa.Column("expires_hours", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["set_id"], ["approval_policy_set.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("set_id", "action"),
    )
    op.create_table(
        "approval_request",
        sa.Column("id", KEY, nullable=False),
        sa.Column("organization_id", KEY, nullable=False),
        sa.Column("project_id", KEY, nullable=False),
        sa.Column("app_id", KEY, nullable=True),
        sa.Column("kind", SHORT, nullable=False),
        sa.Column("action", SHORT, nullable=False),
        sa.Column("scope", SHORT, nullable=True),
        sa.Column("criticality", SHORT, nullable=True),
        sa.Column("version", SHORT, nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("status", SHORT, nullable=False, server_default="pending"),
        sa.Column("requested_by", KEY, nullable=True),
        sa.Column("requested_via", SHORT, nullable=True),
        sa.Column("agent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("job_id", KEY, nullable=True),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("snapshot", sa.Text(), nullable=False),
        sa.Column("policy", sa.Text(), nullable=False),
        sa.Column("approvers", sa.Text(), nullable=False),
        sa.Column("required", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        _created(),
        sa.Column("opened_at", sa.DateTime(), nullable=True),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
        sa.Column("emailed_at", sa.DateTime(), nullable=True),
        sa.Column("reminded_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organization.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["project_id"], ["project.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["app_id"], ["app.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requested_by"], ["user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_approval_request_org_status",
        "approval_request",
        ["organization_id", "status"],
    )
    op.create_index("ix_approval_request_job", "approval_request", ["job_id"])
    op.create_index(
        "ix_approval_request_status_expires",
        "approval_request",
        ["status", "expires_at"],
    )
    op.create_table(
        "approval_decision",
        sa.Column("id", KEY, nullable=False),
        sa.Column("request_id", KEY, nullable=False),
        sa.Column("user_id", KEY, nullable=False),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("decision", SHORT, nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("via", SHORT, nullable=True),
        _created("at"),
        sa.ForeignKeyConstraint(
            ["request_id"], ["approval_request.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("request_id", "user_id"),
    )
    op.create_table(
        "approval_event",
        sa.Column("id", KEY, nullable=False),
        sa.Column("organization_id", KEY, nullable=False),
        sa.Column("request_id", KEY, nullable=False),
        sa.Column("kind", SHORT, nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        _created("at"),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organization.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["request_id"], ["approval_request.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_approval_event_org_at", "approval_event", ["organization_id", "at"]
    )
    op.create_index("ix_approval_event_request", "approval_event", ["request_id"])


def downgrade() -> None:
    op.drop_index("ix_approval_event_request", table_name="approval_event")
    op.drop_index("ix_approval_event_org_at", table_name="approval_event")
    op.drop_table("approval_event")
    op.drop_table("approval_decision")
    op.drop_index("ix_approval_request_status_expires", table_name="approval_request")
    op.drop_index("ix_approval_request_job", table_name="approval_request")
    op.drop_index("ix_approval_request_org_status", table_name="approval_request")
    op.drop_table("approval_request")
    op.drop_table("approval_policy")
    op.drop_index("ix_approval_policy_set_org", table_name="approval_policy_set")
    op.drop_table("approval_policy_set")
