"""Indexes on the filters, sorts and joins the API runs most; the job claim index follows the claim order, priority descending. Built CONCURRENTLY on PostgreSQL so a live table keeps taking writes

Revision ID: 0053
Revises: 0052
"""

from typing import Any

import sqlalchemy as sa
from alembic import op

revision = "0053"
down_revision = "0052"
branch_labels = None
depends_on = None

IndexSpec = tuple[str, str, list[Any], dict[str, Any]]

NAME_PREFIX: dict[str, Any] = {"mysql_length": {"name": 191}}

INDEXES: tuple[IndexSpec, ...] = (
    ("ix_ci_run_app_started", "ci_run", ["app_id", "started_at"], {}),
    ("ix_job_app_kind_created", "job", ["app_id", "kind", "created_at"], {}),
    (
        "ix_job_claim_order",
        "job",
        ["status", sa.desc(sa.column("priority")), "created_at"],
        {},
    ),
    ("ix_deployment_job", "deployment", ["job_id"], {}),
    ("ix_deployment_status_app", "deployment", ["status", "app_id"], {}),
    ("ix_deployment_event_deployment", "deployment_event", ["deployment_id"], {}),
    ("ix_team_member_team_user", "team_member", ["team_id", "user_id"], {}),
    ("ix_project_org_name", "project", ["organization_id", "name"], NAME_PREFIX),
    ("ix_project_team", "project", ["team_id"], {}),
    ("ix_team_org_name", "team", ["organization_id", "name"], NAME_PREFIX),
    ("ix_api_token_client_token_name", "api_token_client", ["token_id", "name"], {}),
    ("ix_api_token_user", "api_token", ["user_id"], {}),
    ("ix_session_user", "session", ["user_id"], {}),
    ("ix_invitation_org_status", "invitation", ["organization_id", "status"], {}),
)
REPLACED: IndexSpec = ("ix_job_claim", "job", ["status", "priority", "created_at"], {})


def _present(table: str) -> set[str | None]:
    return {ix["name"] for ix in sa.inspect(op.get_bind()).get_indexes(table)}


def _online() -> dict[str, Any]:
    if op.get_bind().dialect.name == "postgresql":
        return {"postgresql_concurrently": True}

    return {}


def _create(name: str, table: str, columns: list[Any], options: dict[str, Any]) -> None:
    if name not in _present(table):
        op.create_index(name, table, columns, **options, **_online())


def _drop(name: str, table: str) -> None:
    if name in _present(table):
        op.drop_index(name, table_name=table, **_online())


def upgrade() -> None:
    with op.get_context().autocommit_block():
        for index in INDEXES:
            _create(*index)

        _drop(REPLACED[0], REPLACED[1])


def downgrade() -> None:
    with op.get_context().autocommit_block():
        _create(*REPLACED)

        for name, table, _, _ in reversed(INDEXES):
            _drop(name, table)
