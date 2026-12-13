"""GitHub: git-flow as repository rulesets, the platform's GitHub App the only bypass actor."""

from __future__ import annotations

import contextlib
import re
import urllib.parse
from typing import Any

from action_platform.abc.branch_protection import BranchProtection
from action_platform.core.flow.protection import (
    BRANCH_DELETION,
    BRANCH_DELETION_OPEN,
    DELETION,
    DIRECT_PUSH,
    FORCE_PUSH,
    INACTIVE,
    NATIVE,
    PULL_REQUEST,
    RELEASE_BRANCHES,
    RELEASE_BRANCHES_OPEN,
    RELEASE_REFS,
    RELEASE_RULES,
    REQUIRED_CHECKS,
    UNAVAILABLE_PLAN,
    Identity,
    Policy,
    ProtectionState,
    check_rules,
)
from action_platform.providers.protection.http import HostRefused, Send, sender

RULESET = "action-platform git-flow"
NAMES_RULESET = "action-platform git-flow names"
RELEASES_RULESET = "action-platform git-flow releases"
PLAN_REFUSAL = re.compile(r"upgrade to github pro|make this repository public", re.I)
PLAN_UNAVAILABLE = (
    "Not available: private repositories on GitHub Free can't have rulesets."
)
HEAD_DELETION_EXPOSED = (
    "GitHub deletes head branches on merge while {branches} can be deleted: merging a "
    "pull request from one of them deletes it; turn `delete_branch_on_merge` off "
    "(applying protection does)"
)
HEAD_DELETION_OFF = (
    "turned `delete_branch_on_merge` off: {branches} can be deleted on this repository "
    "and GitHub would delete one merged as a pull request's head"
)
HEAD_DELETION_KEPT = (
    "could not turn `delete_branch_on_merge` off ({reason}): turn it off in the "
    "repository settings"
)
PULL_REQUEST_PARAMETERS = {
    "required_approving_review_count": 0,
    "dismiss_stale_reviews_on_push": False,
    "require_code_owner_review": False,
    "require_last_push_approval": False,
    "required_review_thread_resolution": False,
}


class GithubProtection(BranchProtection):
    kind = "github"

    def __init__(
        self,
        repo: str,
        token: str,
        base_url: str | None = None,
        app: Identity | None = None,
        send: Send | None = None,
    ) -> None:
        self.repo = repo
        self.app = app
        self.send = send or sender(
            (base_url or "https://api.github.com").rstrip("/"),
            {
                "authorization": f"Bearer {token}",
                "accept": "application/vnd.github+json",
                "x-github-api-version": "2022-11-28",
            },
        )

    def identity(self) -> Identity | None:
        return self.app

    def ruleset(self, policy: Policy) -> dict[str, Any]:
        rules: list[dict[str, Any]] = [
            {"type": "deletion"},
            {"type": "non_fast_forward"},
            {"type": "pull_request", "parameters": dict(PULL_REQUEST_PARAMETERS)},
        ]

        if policy.checks:
            rules.append(
                {
                    "type": "required_status_checks",
                    "parameters": {
                        "strict_required_status_checks_policy": False,
                        "required_status_checks": [
                            {"context": c} for c in policy.checks
                        ],
                    },
                }
            )

        return {
            "name": RULESET,
            "target": "branch",
            "enforcement": "active",
            "bypass_actors": self._bypass(policy),
            "conditions": {
                "ref_name": {
                    "include": [f"refs/heads/{b}" for b in policy.branches],
                    "exclude": [],
                }
            },
            "rules": rules,
        }

    def releases_ruleset(self, policy: Policy) -> dict[str, Any]:
        return {
            "name": RELEASES_RULESET,
            "target": "branch",
            "enforcement": "active",
            "bypass_actors": self._bypass(policy),
            "conditions": {
                "ref_name": {
                    "include": [f"refs/heads/{r}" for r in RELEASE_REFS],
                    "exclude": [],
                }
            },
            "rules": [{"type": kind} for kind in RELEASE_RULES],
        }

    def names_ruleset(self, policy: Policy) -> dict[str, Any]:
        return {
            "name": NAMES_RULESET,
            "target": "branch",
            "enforcement": "active",
            "bypass_actors": self._bypass(policy),
            "conditions": {"ref_name": {"include": ["~ALL"], "exclude": []}},
            "rules": [
                {
                    "type": "branch_name_pattern",
                    "parameters": {
                        "name": "git-flow branch name",
                        "negate": False,
                        "operator": "regex",
                        "pattern": policy.branch_pattern,
                    },
                },
                {
                    "type": "commit_message_pattern",
                    "parameters": {
                        "name": "Conventional Commits",
                        "negate": False,
                        "operator": "regex",
                        "pattern": policy.commit_pattern,
                    },
                },
            ],
        }

    @staticmethod
    def _bypass(policy: Policy) -> list[dict[str, Any]]:
        if policy.identity is None:
            return []

        return [
            {
                "actor_id": int(policy.identity.id),
                "actor_type": "Integration",
                "bypass_mode": "always",
            }
        ]

    def _state(self, policy: Policy) -> ProtectionState:
        return ProtectionState(
            "github",
            policy.branches,
            policy.checks,
            bypass=f"GitHub App {policy.identity.name}" if policy.identity else None,
        )

    def _find(self, name: str) -> dict[str, Any] | None:
        listing = self.send(
            "GET", f"/repos/{self.repo}/rulesets?includes_parents=false", None
        )

        found = next(
            (
                r
                for r in listing or []
                if r.get("name") == name
                and r.get("source_type", "Repository") == "Repository"
            ),
            None,
        )

        if found is None:
            return None

        return self.send("GET", f"/repos/{self.repo}/rulesets/{found['id']}", None)

    def _refused(self, state: ProtectionState, e: HostRefused) -> ProtectionState:
        if not plan_refused(e):
            return state.refuse(refusal(e))

        state.refuse(PLAN_UNAVAILABLE)
        state.unavailable = UNAVAILABLE_PLAN
        state.signature = self.signature()

        return state

    def signature(self) -> str | None:
        try:
            repo = self.send("GET", f"/repos/{self.repo}", None) or {}
            owner = repo.get("owner") or {}
            visibility = "private" if repo.get("private") else "public"

            if owner.get("type") != "Organization":
                return f"{visibility}:{(owner.get('type') or 'user').lower()}"

            org = (
                self.send("GET", f"/orgs/{urllib.parse.quote(owner['login'])}", None)
                or {}
            )
        except HostRefused:
            return None

        return (
            f"{visibility}:{((org.get('plan') or {}).get('name') or 'unknown').lower()}"
        )

    def enterprise(self) -> bool:
        """Whether the repository's owner is an organization on GitHub Enterprise, the only plan with commit metadata rules."""
        try:
            repo = self.send("GET", f"/repos/{self.repo}", None) or {}
            owner = repo.get("owner") or {}

            if owner.get("type") != "Organization":
                return False

            org = (
                self.send("GET", f"/orgs/{urllib.parse.quote(owner['login'])}", None)
                or {}
            )
        except HostRefused:
            return False

        return ((org.get("plan") or {}).get("name") or "").lower() == "enterprise"

    def status(self, policy: Policy) -> ProtectionState:
        return self._keep_long_lived(self._status(policy), policy, fix=False)

    def _status(self, policy: Policy) -> ProtectionState:
        state = self._state(policy)

        if not policy.branches:
            return state.refuse("the repository has none of main, master or develop")

        try:
            current = self._find(RULESET)
            releases = self._find(RELEASES_RULESET)
            names = self._find(NAMES_RULESET)
        except HostRefused as e:
            return self._refused(state, e)

        if current is None:
            state.refuse(f"no `{RULESET}` ruleset on the repository")
            state.error = None
            state.drift.append(f"ruleset `{RULESET}` missing")

            return state

        self._read(state, current, policy)
        self._read_releases(state, releases, policy)
        native_names = names is not None and self._names_match(names, policy)

        if names is not None and not native_names:
            state.drift.append(f"ruleset `{NAMES_RULESET}` differs from the policy")

        check_rules(state, policy, native_names)

        if state.drift:
            state.changed_by = self._changed_by(current)

        return state

    def _read(
        self, state: ProtectionState, current: dict[str, Any], policy: Policy
    ) -> None:
        by_type = {r.get("type"): r for r in current.get("rules") or []}
        include = set(
            ((current.get("conditions") or {}).get("ref_name") or {}).get("include")
            or []
        )
        wanted = {f"refs/heads/{b}" for b in policy.branches}
        active = current.get("enforcement") == "active"
        actors = {
            (a.get("actor_type"), str(a.get("actor_id")))
            for a in current.get("bypass_actors") or []
        }
        expected = {("Integration", policy.identity.id)} if policy.identity else set()

        if not active:
            state.drift.append(f"ruleset enforcement is {current.get('enforcement')}")

        if not wanted <= include:
            state.drift.append(
                "branches not covered: "
                + ", ".join(sorted(b[11:] for b in wanted - include))
            )

        if actors - expected:
            state.drift.append(
                "bypass granted to "
                + ", ".join(f"{t} {i}" for t, i in sorted(actors - expected, key=str))
            )

        if expected - actors:
            state.drift.append("the platform's GitHub App is not a bypass actor")

        def native(rule: str, kind: str, detail: str) -> None:
            if active and kind in by_type and wanted <= include:
                state.set(rule, NATIVE, detail)
            else:
                state.set(rule, INACTIVE, f"the ruleset has no active `{kind}` rule")

                if kind not in by_type:
                    state.drift.append(f"rule `{kind}` missing")

        native(
            DIRECT_PUSH,
            "pull_request",
            "changes reach the branch only through a pull request",
        )
        native(PULL_REQUEST, "pull_request", "required by the ruleset")
        native(FORCE_PUSH, "non_fast_forward", "blocked by the ruleset")
        native(DELETION, "deletion", "blocked by the ruleset")

        if not policy.checks:
            state.set(
                REQUIRED_CHECKS,
                INACTIVE,
                "the repository's CI reports no check the platform can require",
            )

            return

        checks = by_type.get("required_status_checks") or {}
        required = {
            c.get("context")
            for c in (checks.get("parameters") or {}).get("required_status_checks")
            or []
        }
        missing = [c for c in policy.checks if c not in required]

        if active and not missing:
            state.set(REQUIRED_CHECKS, NATIVE, "required: " + ", ".join(policy.checks))
        else:
            state.set(
                REQUIRED_CHECKS,
                INACTIVE,
                "not required: " + ", ".join(missing or policy.checks),
            )
            state.drift.append(
                "required checks missing: " + ", ".join(missing or policy.checks)
            )

    def _read_releases(
        self, state: ProtectionState, releases: dict[str, Any] | None, policy: Policy
    ) -> None:
        state.set(BRANCH_DELETION, INACTIVE, BRANCH_DELETION_OPEN)

        if releases is None:
            state.set(RELEASE_BRANCHES, INACTIVE, f"no `{RELEASES_RULESET}` ruleset")
            state.drift.append(f"ruleset `{RELEASES_RULESET}` missing")

            return

        include = set(
            ((releases.get("conditions") or {}).get("ref_name") or {}).get("include")
            or []
        )
        wanted = {f"refs/heads/{r}" for r in RELEASE_REFS}
        kinds = {r.get("type") for r in releases.get("rules") or []}
        actors = {
            (a.get("actor_type"), str(a.get("actor_id")))
            for a in releases.get("bypass_actors") or []
        }
        expected = {("Integration", policy.identity.id)} if policy.identity else set()
        problems = []

        if releases.get("enforcement") != "active":
            problems.append(
                f"ruleset `{RELEASES_RULESET}` enforcement is {releases.get('enforcement')}"
            )

        if not wanted <= include:
            problems.append(
                f"ruleset `{RELEASES_RULESET}` does not cover "
                + ", ".join(sorted(r[11:] for r in wanted - include))
            )

        problems.extend(
            f"ruleset `{RELEASES_RULESET}` has no `{kind}`"
            for kind in RELEASE_RULES
            if kind not in kinds
        )

        if actors != expected:
            problems.append(
                f"ruleset `{RELEASES_RULESET}` bypass differs from the platform's GitHub App"
            )

        state.drift.extend(problems)

        if problems:
            state.set(RELEASE_BRANCHES, INACTIVE, "; ".join(problems))
        else:
            state.set(
                RELEASE_BRANCHES,
                NATIVE,
                "creating, pushing to, force-pushing and deleting "
                + ", ".join(RELEASE_REFS)
                + " reserved for the GitHub App; "
                + RELEASE_BRANCHES_OPEN,
            )

    def _names_match(self, names: dict[str, Any], policy: Policy) -> bool:
        patterns = {
            r.get("type"): (r.get("parameters") or {}).get("pattern")
            for r in names.get("rules") or []
        }

        return names.get("enforcement") == "active" and patterns == {
            "branch_name_pattern": policy.branch_pattern,
            "commit_message_pattern": policy.commit_pattern,
        }

    def _changed_by(self, current: dict[str, Any]) -> str | None:
        try:
            history = self.send(
                "GET",
                f"/repos/{self.repo}/rulesets/{current['id']}/history?per_page=1",
                None,
            )
        except HostRefused:
            return None

        actor = ((history or [{}])[0] or {}).get("actor") or {}

        if not actor:
            return None

        return f"{actor.get('type', 'actor')} {actor.get('id')}".strip()

    def apply(self, policy: Policy) -> ProtectionState:
        return self._keep_long_lived(self._apply(policy), policy, fix=True)

    def _apply(self, policy: Policy) -> ProtectionState:
        state = self._state(policy)

        if policy.identity is None:
            return state.refuse(
                "the platform has no GitHub App identity to exempt; nothing was applied"
            )

        if not policy.branches:
            return state.refuse("the repository has none of main, master or develop")

        try:
            self._put(RULESET, self.ruleset(policy))
        except HostRefused as e:
            return self._refused(state, e)

        with contextlib.suppress(HostRefused):
            self._put(RELEASES_RULESET, self.releases_ruleset(policy))

        if self.enterprise():
            with contextlib.suppress(HostRefused):
                self._put(NAMES_RULESET, self.names_ruleset(policy))

        return self._status(policy)

    def _keep_long_lived(
        self, state: ProtectionState, policy: Policy, fix: bool
    ) -> ProtectionState:
        """Where the deletion rule does not hold main, master and develop, GitHub's automatic head-branch deletion is the one way left to lose them on a merge: flagged as drift, or turned off when `fix`."""
        deletion = state.rule(DELETION)

        if policy.identity is None or not policy.branches:
            return state

        if deletion is not None and deletion.mode == NATIVE:
            return state

        try:
            repo = self.send("GET", f"/repos/{self.repo}", None) or {}
        except HostRefused:
            return state

        if not repo.get("delete_branch_on_merge"):
            return state

        branches = ", ".join(policy.branches)

        if not fix:
            state.drift.append(HEAD_DELETION_EXPOSED.format(branches=branches))

            return state

        try:
            self.send("PATCH", f"/repos/{self.repo}", {"delete_branch_on_merge": False})
        except HostRefused as e:
            state.drift.append(HEAD_DELETION_EXPOSED.format(branches=branches))
            state.drift.append(HEAD_DELETION_KEPT.format(reason=e.detail or str(e)))

            return state

        state.changes.append(HEAD_DELETION_OFF.format(branches=branches))

        return state

    def _put(self, name: str, body: dict[str, Any]) -> None:
        current = self._find(name)

        if current is None:
            self.send("POST", f"/repos/{self.repo}/rulesets", body)
        else:
            self.send("PUT", f"/repos/{self.repo}/rulesets/{current['id']}", body)

    def contexts(self, origin: str) -> tuple[str, ...]:
        try:
            pulls = self.send(
                "GET", f"/repos/{self.repo}/pulls?state=closed&per_page=20", None
            )
        except HostRefused:
            return ()

        heads = [
            p["head"]["sha"]
            for p in pulls or []
            if p.get("merged_at") and (p.get("head") or {}).get("sha")
        ][:5]
        found: set[str] = set()

        for sha in heads:
            try:
                status = self.send(
                    "GET", f"/repos/{self.repo}/commits/{sha}/status", None
                )
            except HostRefused:
                continue

            for s in (status or {}).get("statuses") or []:
                if (s.get("target_url") or "").startswith(
                    origin.rstrip("/") + "/"
                ) and s.get("context"):
                    found.add(s["context"])

        return tuple(sorted(found))


def plan_refused(e: HostRefused) -> bool:
    return e.status == 403 and bool(PLAN_REFUSAL.search(e.detail or str(e)))


def refusal(e: HostRefused) -> str:
    detail = e.detail or str(e)

    if e.status in (403, 404):
        return f"GitHub refused rulesets on this repository ({e.status}): {detail}"

    return f"GitHub answered {e.status or 'an error'}: {detail}"


__all__ = [
    "GithubProtection",
    "HEAD_DELETION_EXPOSED",
    "HEAD_DELETION_KEPT",
    "HEAD_DELETION_OFF",
    "NAMES_RULESET",
    "PLAN_UNAVAILABLE",
    "RELEASES_RULESET",
    "RULESET",
    "plan_refused",
    "refusal",
]
