"""Who sees a project's live activity: every cell of the contract's table, one row per role and audience, so a change to the rule shows as one diff."""

from __future__ import annotations

import pytest

from app.modules.live.services import Level, ProjectFacts, Sharing, Viewer, visible

ORG = "org-acme"
TEAM = "team-web"
OTHER_TEAM = "team-ops"
ME = "person-ana"
SOMEONE = "person-bob"
PROJECT = ProjectFacts("project-web", ORG, TEAM)

N, S, L = Level.NONE, Level.STATUS, Level.LOGS

TABLE = [
    ("owner", "me", S, S, L, L),
    ("owner", "team", S, S, L, L),
    ("owner", "project", S, S, L, L),
    ("owner", "org", S, S, L, L),
    ("admin", "me", S, S, L, L),
    ("admin", "team", S, S, L, L),
    ("admin", "project", S, S, L, L),
    ("admin", "org", S, S, L, L),
    ("maintainer", "me", S, N, L, N),
    ("maintainer", "team", S, S, L, L),
    ("maintainer", "project", S, S, L, L),
    ("maintainer", "org", S, S, L, L),
    ("deployer", "me", S, N, L, N),
    ("deployer", "team", S, S, L, L),
    ("deployer", "project", S, S, L, L),
    ("deployer", "org", S, S, L, L),
    ("developer", "me", S, N, L, N),
    ("developer", "team", S, S, L, L),
    ("developer", "project", S, S, L, L),
    ("developer", "org", S, S, L, L),
    ("viewer", "me", S, N, S, N),
    ("viewer", "team", S, S, S, S),
    ("viewer", "project", S, S, S, S),
    ("viewer", "org", S, S, S, S),
    ("teamless", "me", S, N, L, N),
    ("teamless", "team", N, N, N, N),
    ("teamless", "project", N, N, N, N),
    ("teamless", "org", S, S, L, L),
    ("outsider", "me", N, N, N, N),
    ("outsider", "team", N, N, N, N),
    ("outsider", "project", N, N, N, N),
    ("outsider", "org", N, N, N, N),
]


def viewer_as(role: str, project_limit: str | None = None) -> Viewer:
    """Ana as `role`: owner or admin of the organization, a member with a team role in the team owning the project, a member of another team only, or no member at all."""
    if role == "outsider":
        return Viewer(ME, {"org-beta": "owner"}, {}, project_limit)

    if role in ("owner", "admin"):
        return Viewer(ME, {ORG: role}, {}, project_limit)

    if role == "teamless":
        return Viewer(ME, {ORG: "member"}, {OTHER_TEAM: "developer"}, project_limit)

    return Viewer(ME, {ORG: "member"}, {TEAM: role}, project_limit)


CELLS = [
    pytest.param(
        role,
        audience,
        detail,
        person,
        expected,
        id=f"{role}-{audience}-{detail}-{'own' if person == ME else 'other'}",
    )
    for role, audience, own_status, other_status, own_logs, other_logs in TABLE
    for detail, person, expected in (
        ("status", ME, own_status),
        ("status", SOMEONE, other_status),
        ("logs", ME, own_logs),
        ("logs", SOMEONE, other_logs),
    )
]


@pytest.mark.parametrize(("role", "audience", "detail", "person", "expected"), CELLS)
def test_the_visibility_table(role, audience, detail, person, expected):
    sharing = Sharing(enabled=True, audience=audience, detail=detail)

    assert visible(viewer_as(role), PROJECT, sharing, person) is expected


@pytest.mark.parametrize("role", sorted({row[0] for row in TABLE}))
def test_a_project_that_does_not_share_is_hidden_from_everyone(role):
    for audience in ("me", "team", "project", "org"):
        sharing = Sharing(enabled=False, audience=audience, detail="logs")

        assert visible(viewer_as(role), PROJECT, sharing, ME) is Level.NONE


def test_a_token_limited_to_another_project_sees_nothing_of_this_one():
    sharing = Sharing(enabled=True, audience="org", detail="logs")

    assert visible(viewer_as("owner", "project-ops"), PROJECT, sharing, ME) is N
    assert visible(viewer_as("owner", PROJECT.id), PROJECT, sharing, ME) is L
