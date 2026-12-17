"""Read-only checks of an organization's repositories: branch protection of the default branch and the settings of each repository."""

from __future__ import annotations

import urllib.parse
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from typing import Any, TypeVar

from action_platform.core.service_access import AccessError, Http, Response
from action_platform.providers.access.github.models import (
    BranchProtection,
    OrgSettings,
    RepoProtection,
    RepoSettings,
    RepoSettingsChange,
    RepoSettingsDiff,
    RepoSettingsPlan,
)

WORKERS = 8

T = TypeVar("T")
R = TypeVar("R")


def _each(read: Callable[[T], R], items: Iterable[T]) -> list[R]:
    """`read` applied to every item, at most `WORKERS` at a time, in the order of `items`."""
    items = list(items)

    if len(items) < 2:
        return [read(i) for i in items]

    with ThreadPoolExecutor(max_workers=min(WORKERS, len(items))) as pool:
        return list(pool.map(read, items))


class Org:
    def __init__(self, http: Http, org: str) -> None:
        self.http = http
        self.org = org

    def repos(self, only: str | None = None) -> list[dict[str, Any]]:
        if only:
            return [self._ok(f"repos/{self.org}/{only}")]

        return list(
            self.http.pages(f"orgs/{self.org}/repos", {"type": "all", "per_page": 100})
        )

    def branch_protection(self, only: str | None = None) -> BranchProtection:
        return BranchProtection(
            org=self.org, repos=_each(self._protection, self.repos(only))
        )

    def repo_settings(self, only: str | None = None) -> OrgSettings:
        if only:
            return OrgSettings(
                org=self.org, repos=_each(self._settings, self.repos(only))
            )

        return OrgSettings(org=self.org, repos=_each(self._read_settings, self.repos()))

    def _read_settings(self, repo: dict[str, Any]) -> RepoSettings:
        return self._settings(self._ok(f"repos/{self.org}/{repo['name']}"))

    def plan_repo_settings(
        self, change: RepoSettingsChange, only: str | None = None
    ) -> RepoSettingsPlan:
        """What `change` would modify: each repository whose settings differ from it, archived ones set apart. Reads only."""
        wanted = change.fields()
        plan = RepoSettingsPlan(org=self.org)

        for repo in self.repo_settings(only).repos:
            if repo.archived:
                plan.skipped[repo.repo] = "archived"

                continue

            now = repo.model_dump()
            before = {k: now.get(k) for k in wanted}

            if all(before[k] == v for k, v in wanted.items()):
                continue

            plan.repos.append(
                RepoSettingsDiff(
                    repo=repo.repo,
                    before=before,
                    after={k: v for k, v in wanted.items() if before[k] != v},
                )
            )

        return plan

    def set_repo_settings(
        self, change: RepoSettingsChange, only: str | None = None
    ) -> RepoSettingsPlan:
        """Write `change` on every repository `plan_repo_settings` lists; a repository the host refuses is reported in `errors` and the rest still change."""
        plan = self.plan_repo_settings(change, only)
        plan.apply = True

        for diff in plan.repos:
            res = self.http.send("PATCH", f"repos/{self.org}/{diff.repo}", diff.after)

            if res.status >= 400:
                plan.errors[diff.repo] = f"{res.status}: {_message(res)}"

        plan.applied = bool(plan.repos) and len(plan.errors) < len(plan.repos)

        return plan

    def _ok(self, path: str) -> dict[str, Any]:
        res = self.http.send("GET", path)

        if res.status >= 400:
            raise AccessError(
                f"github: GET /{path} answered {res.status}: {_message(res)}"
            )

        return res.data

    def _protection(self, repo: dict[str, Any]) -> RepoProtection:
        name = repo["name"]
        branch = repo.get("default_branch") or ""
        out = RepoProtection(
            repo=name, default_branch=branch, archived=bool(repo.get("archived"))
        )
        base = f"repos/{self.org}/{name}"
        quoted = urllib.parse.quote(branch, safe="")
        classic = self.http.send("GET", f"{base}/branches/{quoted}/protection")
        rules = self.http.send("GET", f"{base}/rules/branches/{quoted}")
        none = classic.status == 404 and _message(classic) == "Branch not protected"

        for res in (classic, rules):
            if res.status >= 400 and not (res is classic and none):
                out.note = f"{res.status}: {_message(res)}"

                return out

        kinds = [r["type"] for r in rules.data or []]
        reviews = [0]
        checks: set[str] = set()
        force = True

        if not none:
            data = classic.data
            reviews.append(
                (data.get("required_pull_request_reviews") or {}).get(
                    "required_approving_review_count", 0
                )
            )
            status = data.get("required_status_checks") or {}
            checks.update(
                [c["context"] for c in status.get("checks") or []]
                or status.get("contexts")
                or []
            )
            force = bool((data.get("allow_force_pushes") or {}).get("enabled"))

        for rule in rules.data or []:
            params = rule.get("parameters") or {}

            if rule["type"] == "pull_request":
                reviews.append(params.get("required_approving_review_count", 0))
            elif rule["type"] == "required_status_checks":
                checks.update(
                    c["context"] for c in params.get("required_status_checks") or []
                )

        out.protected = not none or bool(kinds)
        out.rule_types = sorted(set(kinds))
        out.required_reviews = max(reviews)
        out.required_status_checks = sorted(checks)
        out.force_pushes_allowed = force and "non_fast_forward" not in kinds

        return out

    def _settings(self, repo: dict[str, Any]) -> RepoSettings:
        name = repo["name"]
        found = repo.get("security_and_analysis")

        def status(key: str) -> str | None:
            return ((found or {}).get(key) or {}).get("status")

        alerts = self.http.send("GET", f"repos/{self.org}/{name}/vulnerability-alerts")

        return RepoSettings(
            repo=name,
            visibility=repo.get("visibility")
            or ("private" if repo["private"] else "public"),
            default_branch=repo.get("default_branch") or "",
            archived=bool(repo.get("archived")),
            delete_branch_on_merge=repo.get("delete_branch_on_merge"),
            allow_auto_merge=repo.get("allow_auto_merge"),
            secret_scanning=status("secret_scanning"),
            secret_scanning_push_protection=status("secret_scanning_push_protection"),
            dependabot_alerts=_enabled(alerts),
            dependabot_security_updates=status("dependabot_security_updates"),
        )


def _enabled(res: Response) -> bool | None:
    if res.status == 204:
        return True

    if res.status == 404 and "disabled" in _message(res):
        return False

    return None


def _message(res: Response) -> str:
    if isinstance(res.data, dict):
        return str(res.data.get("message", ""))[:300]

    return str(res.data or "")[:300]
