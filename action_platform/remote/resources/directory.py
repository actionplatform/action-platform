"""The organization: projects, teams, members, invitations, plugin options, identity tokens."""

from __future__ import annotations

from typing import Any

from action_platform.remote.resources.base import (
    Resource,
    _as,
    _held,
    _or_held,
    _segment,
)
from action_platform.remote.schemas import (
    AppRef,
    ApprovalHeld,
    ArchivedFilter,
    Created,
    InvitationRow,
    MemberRow,
    Ok,
    OrganizationRow,
    PluginOptions,
    ProjectRow,
    TeamRow,
)


class DirectoryAPI(Resource):
    def organizations(self) -> list[OrganizationRow]:
        return _as(list[OrganizationRow], self._call("GET", "organizations"))

    def projects(
        self,
        organization: str | None = None,
        ci: bool = False,
        archived: ArchivedFilter = "exclude",
    ) -> list[ProjectRow]:
        """The projects with their apps; with `ci`, each app carries the kind of CI it has. `archived`: `exclude` leaves archived ones out, `include` lists them marked, `only` lists just them."""
        return _as(
            list[ProjectRow],
            self._call(
                "GET",
                "projects",
                None,
                organization,
                ci="true" if ci else None,
                archived=None if archived == "exclude" else archived,
            ),
        )

    def archive_project(
        self, project_id: str, archived: bool, organization: str | None = None
    ) -> ProjectRow:
        return _as(
            ProjectRow,
            self._call(
                "PUT",
                f"projects/{_segment(project_id)}/archived",
                {"archived": archived},
                organization,
            ),
        )

    def archive_app(
        self,
        project_id: str,
        app_id: str,
        archived: bool,
        organization: str | None = None,
    ) -> AppRef:
        return _as(
            AppRef,
            self._call(
                "PUT",
                f"projects/{_segment(project_id)}/apps/{_segment(app_id)}/archived",
                {"archived": archived},
                organization,
            ),
        )

    def project_context_prompt(
        self, project: str, organization: str | None = None
    ) -> str:
        body = self._call(
            "GET", f"projects/{_segment(project)}/context/prompt", None, organization
        )

        return str((body or {}).get("markdown", ""))

    def teams(self, organization: str | None = None) -> list[TeamRow]:
        return _as(list[TeamRow], self._call("GET", "teams", None, organization))

    def members(self, organization: str | None = None) -> list[MemberRow]:
        return _as(list[MemberRow], self._call("GET", "members", None, organization))

    def create_project(
        self,
        name: str,
        description: str = "",
        organization: str | None = None,
        team_id: str | None = None,
    ) -> Created:
        body: dict[str, Any] = {"name": name, "description": description}

        if team_id:
            body["team_id"] = team_id

        return _as(Created, self._call("POST", "projects", body, organization))

    def create_team(
        self, name: str, description: str = "", organization: str | None = None
    ) -> Created:
        return _as(
            Created,
            self._call(
                "POST",
                "teams",
                {"name": name, "description": description},
                organization,
            ),
        )

    def update_team(
        self,
        team_id: str,
        name: str,
        description: str = "",
        organization: str | None = None,
    ) -> Created:
        return _as(
            Created,
            self._call(
                "PUT",
                f"teams/{_segment(team_id)}",
                {"name": name, "description": description},
                organization,
            ),
        )

    def delete_team(self, team_id: str, organization: str | None = None) -> None:
        self._call("DELETE", f"teams/{_segment(team_id)}", None, organization)

    def add_team_member(
        self,
        team_id: str,
        user_id: str,
        role: str = "developer",
        organization: str | None = None,
    ) -> Ok | ApprovalHeld:
        return _or_held(
            Ok,
            self._call(
                "POST",
                f"teams/{_segment(team_id)}/members",
                {"user_id": user_id, "role": role},
                organization,
            ),
        )

    def set_team_member_role(
        self, team_id: str, user_id: str, role: str, organization: str | None = None
    ) -> Ok | ApprovalHeld:
        return _or_held(
            Ok,
            self._call(
                "PUT",
                f"teams/{_segment(team_id)}/members/{_segment(user_id)}",
                {"role": role},
                organization,
            ),
        )

    def assign_project_team(
        self,
        project_id: str,
        team_id: str | None,
        organization: str | None = None,
    ) -> Ok | ApprovalHeld:
        return _or_held(
            Ok,
            self._call(
                "PUT",
                f"projects/{_segment(project_id)}/team",
                {"team_id": team_id},
                organization,
            ),
        )

    def remove_team_member(
        self, team_id: str, user_id: str, organization: str | None = None
    ) -> ApprovalHeld | None:
        """None once the member is off the team; the held answer when the approval policy holds the change."""
        return _held(
            self._call(
                "DELETE", f"teams/{team_id}/members/{user_id}", None, organization
            )
        )

    def remove_member(self, user_id: str, organization: str | None = None) -> None:
        self._call("DELETE", f"members/{user_id}", None, organization)

    def leave_organization(self, organization: str | None = None) -> None:
        self._call("POST", "organization/leave", None, organization)

    def invitations(self, organization: str | None = None) -> list[InvitationRow]:
        return _as(
            list[InvitationRow], self._call("GET", "invitations", None, organization)
        )

    def invite(
        self,
        email: str,
        role: str,
        organization: str | None = None,
        teams: list[dict[str, str]] | None = None,
    ) -> InvitationRow:
        return _as(
            InvitationRow,
            self._call(
                "POST",
                "invitations",
                {"email": email, "role": role, "teams": teams or []},
                organization,
            ),
        )

    def cancel_invitation(self, id: str, organization: str | None = None) -> None:
        self._call("DELETE", f"invitations/{id}", None, organization)

    def set_member_role(
        self, user_id: str, role: str, organization: str | None = None
    ) -> Ok:
        return _as(
            Ok,
            self._call(
                "PATCH", f"members/{_segment(user_id)}", {"role": role}, organization
            ),
        )

    def plugin_options(
        self, slug: str, organization: str | None = None
    ) -> PluginOptions:
        return _as(
            PluginOptions,
            self._call("GET", f"plugins/{slug}/options", None, organization),
        )

    def set_plugin_options(
        self, slug: str, options: dict[str, Any], organization: str | None = None
    ) -> PluginOptions:
        """Replaces the plugin's options: a key left out is deleted, except a secret, which an empty value keeps and `None` deletes."""
        return _as(
            PluginOptions,
            self._call(
                "PUT", f"plugins/{slug}/options", {"options": options}, organization
            ),
        )

    def identity_token(
        self,
        audience: str,
        project_id: str | None = None,
        app_id: str | None = None,
    ) -> dict:
        """A short-lived OIDC token the platform signs about this organization for `audience` — what a deploy target hands to a cloud instead of a stored key."""
        return self._call(
            "POST",
            "identity/token",
            {"audience": audience, "project_id": project_id, "app_id": app_id},
        )
