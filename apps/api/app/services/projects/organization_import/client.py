"""What a code-host token sees: the GitHub directory, and the one for each host kind."""

from collections.abc import Callable
from typing import Any

from action_platform.core.exception import ProviderError
from app.core.abc import HostDirectory
from app.core.shared.credentials import Credentials
from app.core.shared.http import http
from app.services.projects.organization_import.bitbucket import BitbucketDirectory
from app.services.projects.organization_import.gitlab import GitlabDirectory

PEOPLE_LOOKUP_LIMIT = 200


MEMBERS_HINT = (
    "Teams and people need the GitHub App permission Organization › Members (read) — "
    "update it under the app's settings on GitHub and accept it on the organization — "
    "or a token with the read:org scope."
)


def directory_for(creds: Credentials) -> HostDirectory:
    kinds: dict[str, Callable[[Credentials], HostDirectory]] = {
        "github": GithubDirectory,
        "gitlab": GitlabDirectory,
        "bitbucket": BitbucketDirectory,
    }

    if creds.kind not in kinds:
        raise ProviderError(f"{creds.kind} hosts cannot be imported")

    return kinds[creds.kind](creds)


class GithubDirectory(HostDirectory):
    kind = "github"
    label = "GitHub"

    def __init__(self, creds: Credentials) -> None:
        self.api = (creds.base_url or "").rstrip("/") or "https://api.github.com"
        self.graphql = (
            "https://api.github.com/graphql"
            if self.api == "https://api.github.com"
            else self.api.removesuffix("/api/v3") + "/api/graphql"
        )
        self.headers = {
            "authorization": f"Bearer {creds.token}",
            "x-github-api-version": "2022-11-28",
        }
        self._me: dict[str, Any] | None = None

    def me(self) -> dict[str, Any]:
        if self._me is None:
            self._me = http.get_json(f"{self.api}/user", self.headers)

        return self._me

    def is_user(self, login: str) -> bool:
        return self.me()["login"].lower() == login.lower()

    def hint(self, what: str, login: str) -> str | None:
        return {
            "repositories": (
                f"The GitHub App must be installed on {login} with access to its repositories "
                "(Install the app on GitHub, pick the organization, all repositories); an OAuth token needs the repo scope."
            ),
            "projects": "GitHub Projects need the GitHub App permission Organization › Projects (read) or a token with the read:project scope.",
            "teams": MEMBERS_HINT,
            "people": MEMBERS_HINT,
        }.get(what)

    def organizations(self) -> list[dict[str, Any]]:
        """The account itself, then every organization the token can see: memberships, `/user/orgs`, and the accounts a GitHub App is installed on."""
        me = self.me()
        rows = [
            {
                "login": me["login"],
                "name": me.get("name") or me["login"],
                "kind": "user",
                "avatar": me.get("avatar_url"),
            }
        ]
        seen = {me["login"].lower()}

        for org in self._organization_candidates():
            login = org.get("login")

            if not login or login.lower() in seen:
                continue

            seen.add(login.lower())
            rows.append(
                {
                    "login": login,
                    "name": org.get("description") or org.get("name") or login,
                    "kind": "org",
                    "avatar": org.get("avatar_url"),
                }
            )

        return rows

    def _organization_candidates(self) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []

        for url, pick in (
            (
                f"{self.api}/user/memberships/orgs?state=active",
                lambda m: m.get("organization") or {},
            ),
            (f"{self.api}/user/orgs", lambda o: o),
        ):
            try:
                found.extend(pick(row) for row in http.get_pages(url, self.headers))
            except ProviderError:
                continue

        try:
            installations = http.get_json(
                f"{self.api}/user/installations", self.headers
            )
        except ProviderError:
            installations = {}

        for i in (installations or {}).get("installations", []):
            account = i.get("account") or {}

            if account.get("type") == "Organization":
                found.append(account)

        return found

    def repositories(self, login: str) -> list[dict[str, Any]]:
        url = (
            f"{self.api}/user/repos?affiliation=owner"
            if self.is_user(login)
            else f"{self.api}/orgs/{login}/repos?type=all"
        )

        return [
            {
                "full_name": r["full_name"],
                "name": r["name"],
                "description": r.get("description"),
                "private": bool(r.get("private")),
                "archived": bool(r.get("archived")),
                "fork": bool(r.get("fork")),
                "language": r.get("language"),
                "default_branch": r.get("default_branch") or "main",
                "url": r["clone_url"],
                "pushed_at": r.get("pushed_at"),
            }
            for r in http.get_pages(url, self.headers)
            if r["full_name"].split("/")[0].lower() == login.lower()
        ]

    def teams(self, login: str) -> list[dict[str, Any]]:
        if self.is_user(login):
            return []

        rows = []

        for t in http.get_pages(f"{self.api}/orgs/{login}/teams", self.headers):
            slug = t["slug"]
            members = http.get_pages(
                f"{self.api}/orgs/{login}/teams/{slug}/members", self.headers
            )
            repos = http.get_pages(
                f"{self.api}/orgs/{login}/teams/{slug}/repos", self.headers
            )
            rows.append(
                {
                    "slug": slug,
                    "name": t["name"],
                    "description": t.get("description"),
                    "members": [m["login"] for m in members],
                    "repositories": [r["full_name"] for r in repos],
                }
            )

        return rows

    def projects(self, login: str) -> list[dict[str, Any]]:
        """GitHub Projects (v2) of the organization or user, with the repositories linked to each."""
        owner = "user" if self.is_user(login) else "organization"
        query = (
            f"query($login: String!, $after: String) {{ {owner}(login: $login) {{ "
            "projectsV2(first: 50, after: $after) { nodes { number title shortDescription closed url "
            "repositories(first: 100) { nodes { nameWithOwner } } } "
            "pageInfo { hasNextPage endCursor } } } }"
        )
        rows: list[dict[str, Any]] = []
        after = None

        while True:
            data = http.post_json(
                self.graphql,
                {"query": query, "variables": {"login": login, "after": after}},
                self.headers,
            )

            if data.get("errors"):
                raise ProviderError(
                    "; ".join(e.get("message", "") for e in data["errors"])
                )

            page = ((data.get("data") or {}).get(owner) or {}).get("projectsV2") or {}

            for p in page.get("nodes") or []:
                rows.append(
                    {
                        "number": p["number"],
                        "title": p["title"],
                        "description": p.get("shortDescription"),
                        "closed": bool(p.get("closed")),
                        "url": p.get("url"),
                        "repositories": [
                            r["nameWithOwner"]
                            for r in (p.get("repositories") or {}).get("nodes") or []
                        ],
                    }
                )

            info = page.get("pageInfo") or {}

            if not info.get("hasNextPage"):
                return rows

            after = info.get("endCursor")

    def people(self, login: str) -> list[dict[str, Any]]:
        if self.is_user(login):
            members = [self.me()]
            roles = {self.me()["login"].lower(): "org_admin"}
        else:
            members = http.get_pages(f"{self.api}/orgs/{login}/members", self.headers)
            roles = self._roles(login)

        rows = []

        for m in members[:PEOPLE_LOOKUP_LIMIT]:
            try:
                profile = http.get_json(f"{self.api}/users/{m['login']}", self.headers)
            except ProviderError:
                profile = {}

            rows.append(
                {
                    "login": m["login"],
                    "user_id": _user_id(m, profile),
                    "name": profile.get("name") or m["login"],
                    "email": (profile.get("email") or "").strip().lower() or None,
                    "avatar": m.get("avatar_url"),
                    "role": roles.get(m["login"].lower(), "member"),
                }
            )

        return rows

    def _roles(self, login: str) -> dict[str, str]:
        """Login (lowercase) → org_admin for the organization's owners, team_maintainer for whoever maintains a team."""
        roles: dict[str, str] = {}

        try:
            for t in http.get_pages(f"{self.api}/orgs/{login}/teams", self.headers):
                for m in http.get_pages(
                    f"{self.api}/orgs/{login}/teams/{t['slug']}/members?role=maintainer",
                    self.headers,
                ):
                    roles[m["login"].lower()] = "team_maintainer"
        except ProviderError:
            pass

        for m in http.get_pages(
            f"{self.api}/orgs/{login}/members?role=admin", self.headers
        ):
            roles[m["login"].lower()] = "org_admin"

        return roles


def _user_id(member: dict[str, Any], profile: dict[str, Any]) -> str | None:
    found = member.get("id", profile.get("id"))

    return str(found) if found is not None else None
