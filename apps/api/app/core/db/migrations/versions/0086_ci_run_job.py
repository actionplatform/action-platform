"""ci_run.job: the CI server job a run belongs to, so runs of several jobs of one app keep their own numbers

Revision ID: 0086
Revises: 0085
"""

import sqlalchemy as sa
from alembic import op

revision = "0086"
down_revision = "0085"
branch_labels = None
depends_on = None

TABLE = "ci_run"
OLD = ["app_id", "source", "number"]
NEW = ["app_id", "source", "job", "number"]
UNIQUE = "uq_ci_run_app_source_job_number"
CONVENTION = {"uq": "uq_%(table_name)s_%(column_0_N_name)s"}


def _unique_named(columns: list[str]) -> str | None:
    found = sa.inspect(op.get_bind()).get_unique_constraints(TABLE)

    return next(
        (u["name"] or "" for u in found if list(u["column_names"]) == columns), None
    )


def _columns() -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(TABLE)}


def upgrade() -> None:
    old = _unique_named(OLD)
    present = "job" in _columns()

    if present and old is None:
        return

    with op.batch_alter_table(TABLE, naming_convention=CONVENTION) as batch:
        if not present:
            batch.add_column(
                sa.Column("job", sa.Text(), nullable=False, server_default="")
            )

        if old is not None:
            batch.drop_constraint(
                old or "uq_ci_run_app_id_source_number", type_="unique"
            )

        batch.create_unique_constraint(UNIQUE, NEW)


def downgrade() -> None:
    if "job" not in _columns():
        return

    op.execute(sa.text(f"DELETE FROM {TABLE} WHERE job <> ''"))

    with op.batch_alter_table(TABLE, naming_convention=CONVENTION) as batch:
        if _unique_named(NEW) is not None:
            batch.drop_constraint(UNIQUE, type_="unique")

        batch.drop_column("job")
        batch.create_unique_constraint("uq_ci_run_app_id_source_number", OLD)
