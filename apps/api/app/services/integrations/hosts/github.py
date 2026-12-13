"""GitHub: OAuth and GitHub Apps, manifests, installations and what an installation may do."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any
from urllib.parse import quote, urlencode

from action_platform.core.exception import ProviderError
from app.core.abc import HostProvider
from app.core.shared.credentials import AppKey, Credentials, OAuthApp
from app.core.shared.http import http
from app.services.integrations.hosts.access import (
    AccessReport,
    InstallationStatus,
    Owner,
    Probe,
)
from app.services.integrations.hosts.github_app import GithubApp
from app.services.integrations.hosts.github_permissions import (
    ORGANIZATION_ONLY,
    missing,
    permissions_url,
    problem,
)
from app.services.integrations.hosts.scopes import (
    permissions_for,
    scopes_for,
)
from app.services.integrations.hosts.tokens import TokenResponse

MANIFEST_PERMISSIONS = {
    "administration": "write",
    "contents": "write",
    "workflows": "write",
    "actions": "write",
    "pull_requests": "write",
    "metadata": "read",
    "members": "write",
    "statuses": "read",
    "organization_projects": "read",
    "issues": "write",
    "checks": "read",
}
MANIFEST_EVENTS = [
    "create",
    "delete",
    "pull_request",
    "push",
    "release",
    "workflow_run",
]
API_VERSION = "2022-11-28"
HANDLED = {"administration", "contents", "actions", "members"}


class GithubProvider(HostProvider):
    kind = "github"
    label = "GitHub"
    scopes = "repo workflow read:org delete_repo admin:org read:project"
    callback_hint = "GitHub → Settings → Developer settings → OAuth Apps"

    def web_base(self, app: OAuthApp) -> str:
        return re.sub(
            r"/api/v3$", "", (app.base_url or "https://github.com").rstrip("/")
        )

    def api_base(self, app: OAuthApp) -> str:
        return (
            f"{self.web_base(app)}/api/v3" if app.base_url else "https://api.github.com"
        )

    def stored_base_url(self, app: OAuthApp) -> str | None:
        return self.api_base(app) if app.base_url else None

    def authorize_url(self, app: OAuthApp, origin: str, state: str) -> str:
        params = {
            "client_id": app.client_id,
            "redirect_uri": self.callback_url(origin),
            "state": state,
            "response_type": "code",
            "scope": scopes_for(self.kind, self.scopes),
        }

        return f"{self.web_base(app)}/login/oauth/authorize?{urlencode(params)}"

    def exchange_code(
        self, app: OAuthApp, origin: str, code: str
    ) -> tuple[str, str | None, datetime | None]:
        data = http.post_form(
            f"{self.web_base(app)}/login/oauth/access_token",
            {
                "client_id": app.client_id,
                "client_secret": app.client_secret,
                "code": code,
                "redirect_uri": self.callback_url(origin),
            },
        )

        return TokenResponse(data).read()

    def refresh(
        self, app: OAuthApp, refresh_token: str
    ) -> tuple[str, str | None, datetime | None]:
        data = http.post_form(
            f"{self.web_base(app)}/login/oauth/access_token",
            {
                "client_id": app.client_id,
                "client_secret": app.client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )

        return TokenResponse(data).read()

    def identity(self, app: OAuthApp, access_token: str) -> tuple[str, str | None]:
        user = http.get_json(
            f"{self.api_base(app)}/user", {"authorization": f"Bearer {access_token}"}
        )

        if not user.get("login"):
            raise ProviderError("GitHub: could not read the signed-in user")

        return user["login"], user.get("name")

    def subject(self, app: OAuthApp, access_token: str) -> str | None:
        user = http.get_json(
            f"{self.api_base(app)}/user", {"authorization": f"Bearer {access_token}"}
        )

        return str(user["id"]) if user.get("id") is not None else None

    def manifest(
        self, origin: str, host: str, return_to: str, organization: str
    ) -> dict[str, Any]:
        """The GitHub App manifest an organization sends to GitHub: one app per organization, named after it."""
        return {
            "name": f"AP {organization} ({host})"[:34],
            "url": origin,
            "redirect_url": f"{origin}/api/oauth/github/manifest/callback",
            "callback_urls": [self.callback_url(origin)],
            "setup_url": f"{origin}{return_to}",
            "setup_on_update": True,
            "public": True,
            "request_oauth_on_install": True,
            "hook_attributes": {
                "url": f"{origin}/api/webhooks/github-app",
                "active": True,
            },
            "default_events": MANIFEST_EVENTS,
            "default_permissions": permissions_for(self.kind, MANIFEST_PERMISSIONS),
        }

    def convert_manifest(self, code: str) -> dict[str, Any]:
        """Trade the manifest code for the new app's credentials."""
        data = http.post_form(
            f"https://api.github.com/app-manifests/{quote(code, safe='')}/conversions",
            {},
            {
                "accept": "application/vnd.github+json",
                "x-github-api-version": API_VERSION,
            },
        )

        if not data.get("client_id") or not data.get("client_secret"):
            raise ProviderError("GitHub app creation failed")

        return data

    def app_exists(self, slug: str) -> bool | None:
        """Whether the GitHub App is still on GitHub: None when GitHub cannot say."""
        status, _ = Probe(
            {
                "accept": "application/vnd.github+json",
                "x-github-api-version": API_VERSION,
            }
        ).get(f"https://api.github.com/apps/{quote(slug, safe='')}")

        if status == 200:
            return True

        return False if status == 404 else None

    def owner(self, access_token: str, installation_id: str | None) -> str | None:
        if not installation_id:
            return None

        return self.installation_owner(access_token, installation_id)

    def installation_owner(self, access_token: str, installation_id: str) -> str | None:
        """The account an installation id belongs to."""
        try:
            data = http.get_json(
                "https://api.github.com/user/installations",
                {
                    "authorization": f"Bearer {access_token}",
                    "accept": "application/vnd.github+json",
                },
            )
        except ProviderError:
            return None

        return next(
            (
                i["account"]["login"]
                for i in data.get("installations", [])
                if str(i.get("id")) == installation_id
            ),
            None,
        )

    def access(self, creds: Credentials, app_slug: str | None) -> AccessReport:
        api = (creds.base_url or "").rstrip("/") or "https://api.github.com"
        probe = Probe(
            {
                "authorization": f"Bearer {creds.token}",
                "x-github-api-version": API_VERSION,
            }
        )
        status, me = probe.get(f"{api}/user")

        if not me:
            return AccessReport.refused(self.kind, self.label, status)

        report = AccessReport(
            kind=self.kind,
            login=me["login"],
            install_url=(
                f"https://github.com/apps/{app_slug}/installations/select_target"
                if app_slug
                else None
            ),
        )
        status, listing = probe.get(f"{api}/user/installations")

        if status in (403, 404):
            report.problems.append(
                "This token is not from a GitHub App (personal token): repositories are created with the token's own scopes. Needs `repo` and `workflow`."
            )

            return report

        for i in (listing or {}).get("installations", []):
            report.installations.append(self._installation(api, probe, i))

        self._check(
            report,
            me["login"],
            permissions_url(app_slug) if app_slug and report.installations else None,
        )

        return report

    def _installation(self, api: str, probe: Probe, i: dict[str, Any]) -> Owner:
        selected = None
        selected_total = None

        if i.get("repository_selection") != "all":
            _, repos = probe.get(
                f"{api}/user/installations/{i['id']}/repositories?per_page=100"
            )
            selected = [r["full_name"] for r in (repos or {}).get("repositories", [])]
            selected_total = (repos or {}).get("total_count", len(selected))

        return installation_owner(i, selected, selected_total)

    def app_installations(self, key: AppKey) -> list[Owner]:
        """Every installation of the organization's GitHub App, read with the app's own token."""
        return [installation_owner(i) for i in GithubApp.of(key).installations()]

    @staticmethod
    def _check(
        report: AccessReport, login: str, settings_url: str | None = None
    ) -> None:
        if not report.installations:
            report.problems.append(
                f"The GitHub App is not installed on any account this token can see. Install it on {login} (or the organization that owns the repositories) with access to all repositories."
            )

        for i in report.installations:
            if i.administration != "write":
                report.problems.append(
                    f'{i.account}: repository permission "Administration" is {i.administration}; it must be "Read and write" to create repositories. Change it in the app\'s Permissions & events, then accept the new permissions on the installation.'
                )

            if i.contents != "write":
                report.problems.append(
                    f'{i.account}: repository permission "Contents" is {i.contents}; it must be "Read and write" to push.'
                )

            if i.actions != "write":
                report.problems.append(
                    f'{i.account}: repository permission "Actions" is {i.actions}; it must be "Read and write" — the Activity of an app lists its CI runs and a deploy dispatches the publish workflow. Change it in the app\'s Permissions & events, then accept the new permissions on the installation.'
                )

            members = i.permissions.get("members", "none")

            if i.kind == "org" and members != "write":
                report.problems.append(
                    f'{i.account}: organization permission "Members" is {members}; it must be "Read and write" to manage the organization\'s members and teams under Access. Change it in the app\'s Permissions & events, then accept the new permissions on the installation.'
                )

            needs = {
                name: level
                for name, level in permissions_for(
                    "github", MANIFEST_PERMISSIONS
                ).items()
                if name not in HANDLED
                and (
                    i.kind == "org"
                    or (name in MANIFEST_PERMISSIONS and name not in ORGANIZATION_ONLY)
                )
            }
            lacking = missing(i.permissions, needs)

            if lacking:
                report.problems.append(problem(i.account, lacking, settings_url))

            if i.repositories != "all":
                report.problems.append(
                    f"{i.account}: installed on selected repositories only; new repositories created by the platform will not be reachable. Switch the installation to all repositories."
                )


def installation_owner(
    i: dict[str, Any],
    selected: list[str] | None = None,
    selected_total: int | None = None,
) -> Owner:
    account = i.get("account") or {}
    target_type = i.get("target_type") or account.get("type")
    org = target_type == "Organization"
    login = account["login"]
    permissions = dict(i.get("permissions") or {})
    owner = Owner(
        account=login,
        kind="org" if org else "user",
        repositories="all" if i.get("repository_selection") == "all" else "selected",
        administration=permissions.get("administration", "none"),
        contents=permissions.get("contents", "none"),
        actions=permissions.get("actions", "none"),
        selected=selected,
        configure_url=(
            f"https://github.com/organizations/{login}/settings/installations/{i['id']}"
            if org
            else f"https://github.com/settings/installations/{i['id']}"
        ),
        permissions=permissions,
        installation_id=str(i["id"]) if i.get("id") is not None else None,
        avatar_url=account.get("avatar_url"),
        html_url=account.get("html_url"),
        target_type=target_type if target_type in ("Organization", "User") else None,
        suspended_at=_timestamp(i.get("suspended_at")),
        selected_total=selected_total,
    )
    owner.status = installation_status(owner)

    return owner


def _timestamp(value: str | None) -> datetime | None:
    if not value:
        return None

    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def installation_status(owner: Owner | None) -> InstallationStatus:
    """The one status an installation shows: suspended, then pending permissions, then how many repositories it reaches."""
    if owner is None:
        return InstallationStatus.CREATED

    if owner.suspended_at is not None:
        return InstallationStatus.SUSPENDED

    needs = dict.fromkeys(HANDLED, "write")

    if owner.kind != "org":
        needs.pop("members")

    if missing(owner.permissions, needs):
        return InstallationStatus.PERMISSIONS_PENDING

    if owner.repositories == "all":
        return InstallationStatus.INSTALLED_ALL

    return InstallationStatus.INSTALLED_SELECTED
