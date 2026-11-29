"""team roles: organization roles become owner, admin or member; each team membership carries a role and a project is seen through the team that owns it

Revision ID: 0049
Revises: 0048
"""

import json
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "0049"
down_revision = "0048"
branch_labels = None
depends_on = None

ADMINS = ("owner", "admin")
TEAM_ROLES = ("maintainer", "deployer", "developer", "viewer")
LEGACY = {"member": "developer"}
GENERAL = ("General", "general")

organization = sa.table("organization", sa.column("id", sa.String))
member = sa.table(
    "member",
    sa.column("organization_id", sa.String),
    sa.column("user_id", sa.String),
    sa.column("role", sa.String),
)
team = sa.table(
    "team",
    sa.column("id", sa.String),
    sa.column("organization_id", sa.String),
    sa.column("name", sa.Text),
    sa.column("slug", sa.String),
    sa.column("created_at", sa.DateTime),
)
team_member = sa.table(
    "team_member",
    sa.column("id", sa.String),
    sa.column("team_id", sa.String),
    sa.column("user_id", sa.String),
    sa.column("role", sa.String),
    sa.column("created_at", sa.DateTime),
)
project = sa.table(
    "project",
    sa.column("id", sa.String),
    sa.column("organization_id", sa.String),
    sa.column("team_id", sa.String),
)


def invitation_table(column: str) -> sa.TableClause:
    return sa.table(
        "invitation",
        sa.column("id", sa.String),
        sa.column("organization_id", sa.String),
        sa.column("status", sa.String),
        sa.column("role", sa.String),
        sa.column(column, sa.Text),
    )


def team_role_of(role: str | None) -> str:
    """What an organization role of before meant on every project: owner and admin keep it, a role nobody knows could still read."""
    role = LEGACY.get(role or "", role)

    return role if role in TEAM_ROLES else "viewer"


def moment() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {c["name"] for c in inspector.get_columns("team_member")}

    if "role" not in columns:
        op.add_column(
            "team_member",
            sa.Column(
                "role", sa.String(255), nullable=False, server_default="developer"
            ),
        )

    if "ix_team_member_user" not in {
        i["name"] for i in inspector.get_indexes("team_member")
    }:
        op.create_index("ix_team_member_user", "team_member", ["user_id"])

    invitation = {c["name"] for c in inspector.get_columns("invitation")}

    if "team_ids" in invitation:
        with op.batch_alter_table("invitation") as batch:
            if "teams" in invitation:
                batch.drop_column("team_ids")
            else:
                batch.alter_column(
                    "team_ids", new_column_name="teams", existing_type=sa.Text()
                )

    for (org_id,) in bind.execute(sa.select(organization.c.id)).all():
        migrate_organization(bind, org_id)


def migrate_organization(bind, org_id: str) -> None:
    """Every member keeps exactly what they had: before, a member's role applied to every project of the organization, so each member who is not an admin takes that role in every team, and in General, which owns the projects no team did."""
    roles = dict(
        bind.execute(
            sa.select(member.c.user_id, member.c.role).where(
                member.c.organization_id == org_id
            )
        ).all()
    )
    people = {u: team_role_of(r) for u, r in roles.items() if r not in ADMINS}
    invitations = invitation_table("teams")
    pending = bind.execute(
        sa.select(invitations.c.id, invitations.c.role).where(
            invitations.c.organization_id == org_id,
            invitations.c.status == "pending",
        )
    ).all()
    teamless = [
        p
        for (p,) in bind.execute(
            sa.select(project.c.id).where(
                project.c.organization_id == org_id, project.c.team_id.is_(None)
            )
        ).all()
    ]
    teams = [
        t
        for (t,) in bind.execute(
            sa.select(team.c.id).where(team.c.organization_id == org_id)
        ).all()
    ]
    in_a_team = {
        u
        for (u,) in bind.execute(
            sa.select(team_member.c.user_id).where(team_member.c.team_id.in_(teams))
        ).all()
    }

    if teamless or (set(people) - in_a_team):
        general = general_team(bind, org_id)

        if general not in teams:
            teams.append(general)

        if teamless:
            bind.execute(
                project.update()
                .where(project.c.id.in_(teamless))
                .values(team_id=general)
            )

    for team_id in teams:
        current = dict(
            bind.execute(
                sa.select(team_member.c.user_id, team_member.c.id).where(
                    team_member.c.team_id == team_id
                )
            ).all()
        )

        for user_id, row_id in current.items():
            bind.execute(
                team_member.update()
                .where(team_member.c.id == row_id)
                .values(role=people.get(user_id, "maintainer"))
            )

        for user_id, role in people.items():
            if user_id not in current:
                bind.execute(
                    team_member.insert().values(
                        id=str(uuid.uuid4()),
                        team_id=team_id,
                        user_id=user_id,
                        role=role,
                        created_at=moment(),
                    )
                )

    if people:
        bind.execute(
            member.update()
            .where(
                member.c.organization_id == org_id,
                member.c.user_id.in_(list(people)),
            )
            .values(role="member")
        )

    for invitation_id, role in pending:
        if role in ADMINS:
            continue

        invited = team_role_of(role or "developer")
        targets = teams or [general_team(bind, org_id)]
        bind.execute(
            invitations.update()
            .where(invitations.c.id == invitation_id)
            .values(
                role="member",
                teams=json.dumps({t: invited for t in sorted(targets)}),
            )
        )

    rest = bind.execute(
        sa.select(invitations.c.id, invitations.c.role, invitations.c.teams).where(
            invitations.c.organization_id == org_id,
            invitations.c.status != "pending",
        )
    ).all()

    for invitation_id, role, value in rest:
        ids = team_ids_of(value)
        bind.execute(
            invitations.update()
            .where(invitations.c.id == invitation_id)
            .values(
                role=role if role in ADMINS else "member",
                teams=json.dumps({t: team_role_of(role) for t in ids}) if ids else None,
            )
        )


def general_team(bind, org_id: str) -> str:
    found = bind.execute(
        sa.select(team.c.id).where(
            team.c.organization_id == org_id, team.c.slug == GENERAL[1]
        )
    ).scalar()

    if found:
        return found

    team_id = str(uuid.uuid4())
    bind.execute(
        team.insert().values(
            id=team_id,
            organization_id=org_id,
            name=GENERAL[0],
            slug=GENERAL[1],
            created_at=moment(),
        )
    )

    return team_id


def team_ids_of(value: str | None) -> list[str]:
    try:
        parsed = json.loads(value or "null")
    except ValueError:
        return []

    if isinstance(parsed, dict):
        return [k for k in parsed if isinstance(k, str)]

    if isinstance(parsed, list):
        return [k for k in parsed if isinstance(k, str)]

    return []


def highest(roles: list[str]) -> str:
    known = [r for r in roles if r in TEAM_ROLES]

    if not known:
        return "viewer"

    best = min(TEAM_ROLES.index(r) for r in known)

    return "deployer" if TEAM_ROLES[best] == "maintainer" else TEAM_ROLES[best]


def downgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(
        sa.select(member.c.organization_id, member.c.user_id).where(
            member.c.role == "member"
        )
    ).all()

    for org_id, user_id in rows:
        held = [
            r
            for (r,) in bind.execute(
                sa.select(team_member.c.role)
                .join(team, team.c.id == team_member.c.team_id)
                .where(
                    team.c.organization_id == org_id, team_member.c.user_id == user_id
                )
            ).all()
        ]
        bind.execute(
            member.update()
            .where(member.c.organization_id == org_id, member.c.user_id == user_id)
            .values(role=highest(held))
        )

    invitations = invitation_table("teams")

    for invitation_id, role, value in bind.execute(
        sa.select(invitations.c.id, invitations.c.role, invitations.c.teams)
    ).all():
        try:
            parsed = json.loads(value or "null")
        except ValueError:
            parsed = None

        held = list(parsed.values()) if isinstance(parsed, dict) else []
        bind.execute(
            invitations.update()
            .where(invitations.c.id == invitation_id)
            .values(
                role=role if role in ADMINS else highest(held),
                teams=json.dumps(sorted(team_ids_of(value))) if value else None,
            )
        )

    with op.batch_alter_table("invitation") as batch:
        batch.alter_column("teams", new_column_name="team_ids", existing_type=sa.Text())

    op.drop_index("ix_team_member_user", table_name="team_member")
    op.drop_column("team_member", "role")
