"""Git-flow on the code host for one app: whether it is enforced, the policy its repository gets, what the host enforces now, and the events that changed it."""

from __future__ import annotations

import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any

from action_platform.abc.branch_protection import BranchProtection
from action_platform.abc.source_host import ReadsRepository
from action_platform.core.exception import ActionPlatformError, ConfigError
from action_platform.core.flow.protection import (
    Identity,
    Policy,
    ProtectionSpec,
    ProtectionState,
    declared_checks,
    protected_branches,
)
from action_platform.providers.protection import (
    PROTECTION_KINDS,
    build_branch_protection,
)
from app.core.auth.crypto import Sealer
from app.core.db.database import Sessions
from app.core.db.models import App
from app.core.errors import Invalid
from app.core.shared.clock import now
from app.repositories.protection import ProtectionStore
from app.schemas.common import SourceCredentials
from app.services.integrations.hosts import HostCredentials
from app.services.integrations.hosts.directory import IntegrationsDirectory
from app.services.integrations.hosts.github_app import (
    SETTINGS,
    Fix,
    GithubApp,
    Installation,
)
from app.services.organization import AuditKind, AuditTrail
from app.services.workspace.app_context import AppContext
from app.services.workspace.host import host_reader, host_refs

RECHECK_UNAVAILABLE = timedelta(hours=6)
WORKFLOWS = ".github/workflows"
CI_FILES = {"gitlab": ".gitlab-ci.yml", "bitbucket": "bitbucket-pipelines.yml"}
NEEDS = {"administration": "write", "contents": "write"}
PERMISSION_LABEL = {"administration": "Administration", "contents": "Contents"}

Build = Callable[..., BranchProtection]


@dataclass(frozen=True)
class Access:
    """What the database says about acting on one app's host, read once so the host is asked with no session open."""

    creds: SourceCredentials | None
    enforced: bool
    github: GithubApp | None = None
    oauth: bool = False
    ci_url: str | None = None

    @property
    def kind(self) -> str:
        return self.creds.kind if self.creds and self.creds.kind else ""


class ProtectionService:
    def __init__(
        self,
        sessions: Sessions,
        sealer: Sealer | None,
        context: AppContext,
        build: Build | None = None,
    ) -> None:
        self.sessions = sessions
        self.sealer = sealer
        self.context = context
        self.build = build or build_branch_protection
        self.fix: Fix | None = None

    def spec(self, app: App) -> ProtectionSpec:
        try:
            return self.context.config_of(app).protection
        except ConfigError:
            return ProtectionSpec()

    def organization_default(self, organization_id: str) -> bool:
        with self.sessions() as db:
            return ProtectionStore(db).default(organization_id)

    def enforced(self, organization_id: str, app: App) -> bool:
        return self.spec(app).resolved(self.organization_default(organization_id))

    def weakens(self, organization_id: str, app: App, enforce: bool | None) -> bool:
        """Whether setting `enforce` stops enforcing an app that is enforced now."""
        return stops_enforcing(
            self.spec(app).enforce, enforce, self.organization_default(organization_id)
        )

    def view(self, organization_id: str, app: App) -> dict[str, Any]:
        spec = self.spec(app)

        with self.sessions() as db:
            store = ProtectionStore(db)
            default = store.default(organization_id)
            row = store.of(app.id)
            state = store.state(app.id)

        return {
            "enforce": spec.resolved(default),
            "source": "organization" if spec.enforce is None else "app",
            "organization_default": default,
            "branches": list(spec.branches),
            "state": state,
            "checked_at": row.checked_at if row else None,
            "applied_at": row.applied_at if row else None,
        }

    def set_enforce(
        self,
        organization_id: str,
        app: App,
        enforce: bool | None,
        actor: str | None = None,
    ) -> dict[str, Any]:
        data = dict(self.context.configs.get(app.registry_id) or {})
        gitflow = dict(data.get("gitflow") or {})
        table = dict(gitflow.get("protection") or {})

        if enforce is None:
            table.pop("enforce", None)
        else:
            table["enforce"] = enforce

        if table:
            gitflow["protection"] = table
        else:
            gitflow.pop("protection", None)

        if gitflow:
            data["gitflow"] = gitflow
        else:
            data.pop("gitflow", None)

        self.context.configs.set(app.registry_id, data)
        now_enforced = self.enforced(organization_id, app)

        with self.sessions() as db:
            ProtectionStore(db).record(
                app.id,
                "enabled" if now_enforced else "disabled",
                "Branch protection enforced"
                if now_enforced
                else "Branch protection no longer enforced",
                None
                if now_enforced
                else "the platform stops reapplying the rules; what the host has stays until removed there",
                actor,
            )

        return self.view(organization_id, app)

    def set_default(
        self, organization_id: str, enforce: bool, actor_id: str | None = None
    ) -> None:
        with self.sessions() as db:
            store = ProtectionStore(db)
            before = store.default(organization_id)
            store.set_default(organization_id, enforce)

            if before != enforce:
                AuditTrail(db).record(
                    organization_id,
                    AuditKind.PROTECTION_DEFAULT_CHANGED,
                    actor_id,
                    "default branch protection",
                    before=before,
                    after=enforce,
                )

    def check(self, organization_id: str, app: App) -> ProtectionState:
        """What the host enforces now; stored for the pages."""
        return self._check(self.access(organization_id, app), app)

    def apply(
        self, organization_id: str, app: App, actor: str | None = None
    ) -> ProtectionState:
        return self._apply(self.access(organization_id, app), app, actor)

    def reconcile(self, organization_id: str, app: App) -> ProtectionState | None:
        """For an app whose rules are enforced: read the host, put the policy back when it drifted, and say so in the app's activity."""
        access = self.access(organization_id, app)

        if not access.enforced:
            return None

        held = self._unavailable(access, app)

        if held is not None:
            return held

        current = self._check(access, app)

        with self.sessions() as db:
            row = ProtectionStore(db).of(app.id)

        if row is None or row.applied_at is None:
            return self._apply(access, app, "platform")

        if current.error is not None or not current.drift:
            return current

        with self.sessions() as db:
            ProtectionStore(db).record(
                app.id,
                "drift",
                "Branch protection changed on the host",
                "; ".join(current.drift),
                current.changed_by,
            )

        return self._apply(access, app, "platform")

    def access(self, organization_id: str, app: App) -> Access:
        spec = self.spec(app)

        with self.sessions() as db:
            directory = IntegrationsDirectory(db, self.sealer)
            creds = HostCredentials(directory).for_app(organization_id, app)
            enforced = spec.resolved(ProtectionStore(db).default(organization_id))
            github = creds is not None and creds.kind == "github"
            key = directory.app_key(organization_id, "github") if github else None
            oauth = (
                github and directory.oauth_app(organization_id, "github") is not None
            )
            ci_host = (
                directory.ci_host(organization_id, app.ci_host_id)
                if app.ci_host_id
                else None
            )

        return Access(
            creds=creds,
            enforced=enforced,
            github=GithubApp.of(key) if key else None,
            oauth=oauth,
            ci_url=ci_host.base_url if ci_host else None,
        )

    def _check(self, access: Access, app: App) -> ProtectionState:
        provider, policy, reason = self.target(access, app)
        state = self._read(provider, policy, reason)

        with self.sessions() as db:
            ProtectionStore(db).save(app.id, self._stored(state), access.enforced)

        return state

    def _apply(self, access: Access, app: App, actor: str | None) -> ProtectionState:
        provider, policy, reason = self.target(access, app)

        if reason is not None or provider is None or policy is None:
            state = ProtectionState(access.kind).refuse(reason or "nothing to apply")
        else:
            state = provider.apply(policy)

        with self.sessions() as db:
            store = ProtectionStore(db)
            store.save(app.id, self._stored(state), access.enforced, applied=True)
            _record_apply(store, app, state, actor)

        return state

    def _unavailable(self, access: Access, app: App) -> ProtectionState | None:
        """The stored state when the host cannot have rules on this repository and nothing about the repository changed since: no rules are tried again."""
        with self.sessions() as db:
            store = ProtectionStore(db)
            stored = store.state(app.id)
            row = store.of(app.id)

        if not stored or not stored.get("unavailable") or row is None:
            return None

        state = ProtectionState.from_dict(stored)

        if row.checked_at is not None and now() - row.checked_at < RECHECK_UNAVAILABLE:
            return state

        if self._signature(access, app) != stored.get("signature"):
            return None

        with self.sessions() as db:
            ProtectionStore(db).save(app.id, stored, True)

        return state

    def _signature(self, access: Access, app: App) -> str | None:
        creds = access.creds
        repo = self.context.repo_of(app)

        if creds is None or not creds.token or not creds.kind or not repo:
            return None

        try:
            return self.build(
                creds.kind,
                repo,
                creds.token,
                base_url=creds.base_url,
                username=creds.username,
            ).signature()
        except ActionPlatformError:
            return None

    def _stored(self, state: ProtectionState) -> dict[str, Any]:
        data = state.as_dict()

        if self.fix is not None and state.error is not None:
            data["fix"] = self.fix.as_dict()

        return data

    @staticmethod
    def _read(
        provider: BranchProtection | None,
        policy: Policy | None,
        reason: str | None,
    ) -> ProtectionState:
        if provider is None or policy is None:
            return ProtectionState("").refuse(reason or "no code host")

        if reason is not None:
            state = provider.status(policy)
            state.error = state.error or reason

            return state

        return provider.status(policy)

    def target(
        self, access: Access, app: App
    ) -> tuple[BranchProtection | None, Policy | None, str | None]:
        """The host's provider, the policy for this repository, and why nothing may be applied (None when it may)."""
        self.fix = None
        creds = access.creds

        if creds is None or not creds.token:
            self.fix = Fix("Connect a code host", SETTINGS)

            return None, None, "no code host is connected for this app"

        if creds.kind not in PROTECTION_KINDS:
            raise Invalid(
                f"{creds.kind or 'this host'} has no branch protection the platform can apply"
            )

        repo = self.context.repo_of(app)

        if not repo:
            return None, None, "the app has no repository on the host"

        spec = self.spec(app)
        token, identity, reason = creds.token, None, None

        if creds.kind == "github":
            acting, reason = self.github_access(access, repo)

            if acting is not None:
                token, identity = acting

        reading = (
            creds
            if token == creds.token
            else creds.model_copy(update={"token": token, "username": None})
        )
        branches, declared, unread = self._repository(app, spec, reading, repo)
        reason = "; ".join(r for r in (unread, reason) if r) or None

        provider = self.build(
            creds.kind,
            repo,
            token,
            base_url=creds.base_url,
            username=creds.username,
            app=identity,
        )
        extra = provider.contexts(access.ci_url) if access.ci_url else ()
        policy = Policy(
            branches=branches,
            checks=tuple(dict.fromkeys(declared + spec.checks + extra)),
            identity=identity if creds.kind == "github" else provider.identity(),
        )

        return provider, policy, reason

    def github_access(
        self, access: Access, repo: str
    ) -> tuple[tuple[str, Identity] | None, str | None]:
        """The installation token and identity of the organization's GitHub App on `repo`, or why the platform cannot act as it there."""
        github = access.github

        if github is None:
            if not access.oauth:
                self.fix = Fix("Create the GitHub App", SETTINGS)

                return None, (
                    "the organization has no GitHub App connection; create it under "
                    "Settings → Git, install it on the repository's owner, then apply"
                )

            self.fix = Fix("Create the GitHub App again", SETTINGS)

            return None, (
                "the platform does not hold the private key of the organization's "
                "GitHub App (it was set up before the platform kept it), so it "
                "cannot act as the app; create the GitHub App again under "
                "Settings → Git and install it on the repository's owner"
            )

        try:
            installation = github.installation(repo)
        except ActionPlatformError as e:
            return None, f"the GitHub App {github.name} cannot be reached: {e}"

        if installation is None:
            self.fix = Fix(f"Install {github.name}", github.install_url)

            return None, (
                f"the GitHub App {github.name} is not installed on {repo}; install it "
                f"on {repo.partition('/')[0]} with access to this repository"
            )

        missing = installation.missing(NEEDS)

        if missing:
            self.fix = Fix("Review the app's permissions", installation.review_url)

            return None, _missing_reason(github, installation, missing)

        try:
            token = github.token(repo, installation)
        except ActionPlatformError as e:
            return None, f"GitHub issued no installation token for {repo}: {e}"

        return (token, Identity("github_app", github.app_id, github.name)), None

    def _repository(
        self, app: App, spec: ProtectionSpec, creds: SourceCredentials, repo: str
    ) -> tuple[tuple[str, ...], tuple[str, ...], str | None]:
        """The branches to protect and the checks the CI declares on the default one, read from the host; with why they could not be, when that failed."""
        reader = host_reader(creds, repo)

        if reader is None:
            return spec.branches, (), f"the platform cannot read {repo} on {creds.kind}"

        try:
            url = self.context.registry.get(app.registry_id).url

            if not url:
                return spec.branches, (), f"the app has no url to read {repo} from"

            refs = host_refs(url, creds)
            branches = protected_branches(spec, list(refs.branches))
            source = (
                refs.default_branch
                if refs.default_branch in branches
                else (branches[0] if branches else "")
            )
            checks = ci_checks(reader, repo, source, creds.kind or "") if source else ()
        except ActionPlatformError as e:
            return spec.branches, (), f"cannot read {repo} on {creds.kind}: {e}"

        return branches, checks, None


def enforce_of(data: dict | None) -> bool | None:
    """`[gitflow.protection] enforce` in a stored configuration; None when it does not say or cannot be read, as `ProtectionService.spec` reads it."""
    try:
        return ProtectionSpec.parse((data or {}).get("gitflow")).enforce
    except ConfigError:
        return None


def stops_enforcing(now: bool | None, after: bool | None, default: bool) -> bool:
    """Whether `enforce` going from `now` to `after` ends enforcement; None follows the organization's `default`."""
    return (default if now is None else now) and not (
        default if after is None else after
    )


def ci_checks(
    reader: ReadsRepository, repo: str, branch: str, kind: str
) -> tuple[str, ...]:
    """The platform checks declared by the CI files on `branch`, read from the host."""
    names = [CI_FILES[kind]] if kind in CI_FILES else []

    if kind in ("", "github"):
        names += [
            name
            for name in reader.listing(repo, branch, WORKFLOWS)
            if Path(name).suffix in (".yml", ".yaml")
        ]

    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)

        for name in names:
            if not name or ".." in Path(name).parts or Path(name).is_absolute():
                continue

            text = reader.file(repo, branch, name)

            if text is None:
                continue

            target = base / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")

        return declared_checks(base, kind)


def _missing_reason(
    github: GithubApp, installation: Installation, missing: list[tuple[str, str, str]]
) -> str:
    held = ", ".join(
        f'"{PERMISSION_LABEL.get(name, name)}" is {have} (needs {need})'
        for name, need, have in missing
    )

    return (
        f"the GitHub App {github.name} on {installation.account} lacks a permission: "
        f"{held}. Rulesets need Administration: write and the release push needs "
        "Contents: write. Open the installation on GitHub and accept the new "
        "permissions; if the app itself does not request them, add them under the "
        "app's Permissions & events first"
    )


def _record_apply(
    store: ProtectionStore, app: App, state: ProtectionState, actor: str | None
) -> None:
    if state.error is not None:
        store.record(
            app.id, "failed", "Branch protection not applied", state.error, actor
        )

        return

    native = [r.rule for r in state.rules if r.mode == "native"]
    store.record(
        app.id,
        "applied",
        "Branch protection applied",
        f"{', '.join(state.branches)}: {len(native)} rule(s) enforced by {state.host}",
        actor,
    )
