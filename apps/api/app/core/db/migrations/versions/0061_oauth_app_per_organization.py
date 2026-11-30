"""oauth_app per organization: each organization keeps its own OAuth apps and GitHub App; the platform-wide row is copied to every organization that uses it

Revision ID: 0061
Revises: 0060
"""

import sqlalchemy as sa
from alembic import op

revision = "0061"
down_revision = "0060"
branch_labels = None
depends_on = None

KEY = sa.String(length=36)
SHORT = sa.String(length=255)
FIELDS = (
    "client_id",
    "client_secret_encrypted",
    "base_url",
    "slug",
    "app_id",
    "private_key_encrypted",
    "webhook_secret_encrypted",
    "updated_at",
)


def columns(scoped: bool) -> list[sa.Column]:
    head = (
        [
            sa.Column(
                "organization_id",
                KEY,
                sa.ForeignKey("organization.id", ondelete="CASCADE"),
                nullable=False,
            )
        ]
        if scoped
        else []
    )

    return [
        *head,
        sa.Column("provider", SHORT, nullable=False),
        sa.Column("client_id", sa.Text(), nullable=False),
        sa.Column("client_secret_encrypted", sa.Text(), nullable=False),
        sa.Column("base_url", sa.Text(), nullable=True),
        sa.Column("slug", sa.Text(), nullable=True),
        sa.Column("app_id", sa.Text(), nullable=True),
        sa.Column("private_key_encrypted", sa.Text(), nullable=True),
        sa.Column("webhook_secret_encrypted", sa.Text(), nullable=True),
        sa.Column(
            "updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
    ]


def users_of(bind, provider: str) -> list[str]:
    """The organizations that use the platform-wide app of `provider`: a code host or a service connection of that kind, or a pending login invitation on it; the oldest organization when none does."""
    found = bind.execute(
        sa.text(
            "SELECT organization_id FROM source_host WHERE kind = :p "
            "UNION SELECT organization_id FROM service_connection WHERE kind = :p "
            "UNION SELECT organization_id FROM invitation "
            "WHERE host_kind = :p AND status = 'pending'"
        ),
        {"p": provider},
    ).scalars()
    users = sorted(set(found))

    if users:
        return users

    oldest = bind.execute(
        sa.text("SELECT id FROM organization ORDER BY created_at, id LIMIT 1")
    ).scalar()

    return [oldest] if oldest else []


def upgrade() -> None:
    bind = op.get_bind()
    op.create_table(
        "oauth_app_scoped",
        *columns(True),
        sa.PrimaryKeyConstraint("organization_id", "provider"),
    )
    listed = ", ".join(FIELDS)
    rows = bind.execute(sa.text(f"SELECT provider, {listed} FROM oauth_app")).all()

    for row in rows:
        values = dict(row._mapping)

        for organization_id in users_of(bind, values["provider"]):
            bind.execute(
                sa.text(
                    f"INSERT INTO oauth_app_scoped (organization_id, provider, {listed}) "
                    f"VALUES (:organization_id, :provider, {', '.join(':' + f for f in FIELDS)})"
                ),
                {**values, "organization_id": organization_id},
            )

    op.drop_table("oauth_app")
    op.rename_table("oauth_app_scoped", "oauth_app")


def downgrade() -> None:
    bind = op.get_bind()
    op.create_table(
        "oauth_app_global", *columns(False), sa.PrimaryKeyConstraint("provider")
    )
    listed = ", ".join(FIELDS)
    rows = bind.execute(
        sa.text(
            f"SELECT provider, {listed} FROM oauth_app ORDER BY provider, updated_at DESC, organization_id"
        )
    ).all()
    kept: set[str] = set()

    for row in rows:
        values = dict(row._mapping)

        if values["provider"] in kept:
            continue

        kept.add(values["provider"])
        bind.execute(
            sa.text(
                f"INSERT INTO oauth_app_global (provider, {listed}) "
                f"VALUES (:provider, {', '.join(':' + f for f in FIELDS)})"
            ),
            values,
        )

    op.drop_table("oauth_app")
    op.rename_table("oauth_app_global", "oauth_app")
