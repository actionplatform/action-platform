"""Git-flow on the code host for one app: whether it is enforced, the policy its repository gets, what the host enforces now, and the events that changed it."""

from __future__ import annotations

import tempfile
from datetime import timedelta
from pathlib import Path
from typing import Any, Callable, Optional

from sqlalchemy.orm import Session as DbSession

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
from app.core.db.models import App
from app.core.errors import Invalid
from app.core.shared.clock import now
from app.repositories.protection import ProtectionStore
from app.schemas.common import SourceCredentials
from app.services.integrations.hosts.directory import IntegrationsDirectory
from app.services.integrations.hosts.github_app import (
    SETTINGS,
    Fix,
    GithubApp,
    Installation,
)
from app.services.workspace.app_context import AppContext
from app.services.workspace.host import host_reader, host_refs

RECHECK_UNAVAILABLE = timedelta(hours=6)
WORKFLOWS = ".github/workflows"
CI_FILES = {"gitlab": ".gitlab-ci.yml", "bitbucket": "bitbucket-pipelines.yml"}
NEEDS = {"administration": "write", "contents": "write"}
PERMISSION_LABEL = {"administration": "Administration", "contents": "Contents"}

Build = Callable[..., BranchProtection]


class ProtectionService:
    def __init__(
        self,
        db: DbSession,
        sealer: Optional[Sealer],
        context: AppContext,
        build: Optional[Build] = None,
    ) -> None:
        self.db = db
        self.store = ProtectionStore(db)
        self.directory = IntegrationsDirectory(db, sealer)
        self.context = context
        self.build = build or build_branch_protection
        self.fix: Optional[Fix] = None

    def spec(self, app: App) -> ProtectionSpec:
        try:
            return self.context.config_of(app).protection
        except ConfigError:
            return ProtectionSpec()

    def enforced(self, organization_id: str, app: App) -> bool:
        return self.spec(app).resolved(self.store.default(organization_id))

    def view(self, organization_id: str, app: App) -> dict[str, Any]:
        spec = self.spec(app)
        default = self.store.default(organization_id)
        row = self.store.of(app.id)

        return {
            "enforce": spec.resolved(default),
            "source": "organization" if spec.enforce is None else "app",
            "organization_default": default,
            "branches": list(spec.branches),
            "state": self.store.state(app.id),
            "checked_at": row.checked_at if row else None,
            "applied_at": row.applied_at if row else None,
        }

    def set_enforce(
        self,
        organization_id: str,
        app: App,
        enforce: Optional[bool],
        actor: Optional[str] = None,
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
        self.store.record(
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

    def set_default(self, organization_id: str, enforce: bool) -> None:
        self.store.set_default(organization_id, enforce)

    def check(self, organization_id: str, app: App) -> ProtectionState:
        """What the host enforces now; stored for the pages."""
        provider, policy, reason = self.target(organization_id, app)
        state = self._read(provider, policy, reason, app)
        self.store.save(
            app.id, self._stored(state), self.enforced(organization_id, app)
        )

        return state

    def apply(
        self, organization_id: str, app: App, actor: Optional[str] = None
    ) -> ProtectionState:
        provider, policy, reason = self.target(organization_id, app)

        if reason is not None or provider is None or policy is None:
            state = ProtectionState(self._kind(organization_id, app)).refuse(
                reason or "nothing to apply"
            )
        else:
            state = provider.apply(policy)

        self.store.save(
            app.id,
            self._stored(state),
            self.enforced(organization_id, app),
            applied=True,
        )
        self._record_apply(app, state, actor)

        return state

    def reconcile(self, organization_id: str, app: App) -> Optional[ProtectionState]:
        """For an app whose rules are enforced: read the host, put the policy back when it drifted, and say so in the app's activity."""
        if not self.enforced(organization_id, app):
            return None

        held = self._unavailable(organization_id, app)

        if held is not None:
            return held

        current = self.check(organization_id, app)
        row = self.store.of(app.id)

        if row is None or row.applied_at is None:
            return self.apply(organization_id, app, "platform")

        if current.error is not None or not current.drift:
            return current

        self.store.record(
            app.id,
            "drift",
            "Branch protection changed on the host",
            "; ".join(current.drift),
            current.changed_by,
        )

        return self.apply(organization_id, app, "platform")

    def _unavailable(self, organization_id: str, app: App) -> Optional[ProtectionState]:
        """The stored state when the host cannot have rules on this repository and nothing about the repository changed since: no rules are tried again."""
        stored = self.store.state(app.id)
        row = self.store.of(app.id)

        if not stored or not stored.get("unavailable") or row is None:
            return None

        state = ProtectionState.from_dict(stored)

        if row.checked_at is not None and now() - row.checked_at < RECHECK_UNAVAILABLE:
            return state

        if self._signature(organization_id, app) != stored.get("signature"):
            return None

        self.store.save(app.id, stored, True)

        return state

    def _signature(self, organization_id: str, app: App) -> Optional[str]:
        creds = self.credentials(organization_id, app)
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

    def _record_apply(
        self, app: App, state: ProtectionState, actor: Optional[str]
    ) -> None:
        if state.error is not None:
            self.store.record(
                app.id, "failed", "Branch protection not applied", state.error, actor
            )

            return

        native = [r.rule for r in state.rules if r.mode == "native"]
        self.store.record(
            app.id,
            "applied",
            "Branch protection applied",
            f"{', '.join(state.branches)}: {len(native)} rule(s) enforced by {state.host}",
            actor,
        )

    def _stored(self, state: ProtectionState) -> dict[str, Any]:
        data = state.as_dict()

        if self.fix is not None and state.error is not None:
            data["fix"] = self.fix.as_dict()

        return data

    def _kind(self, organization_id: str, app: App) -> str:
        creds = self.credentials(organization_id, app)

        return creds.kind if creds and creds.kind else ""

    def _read(
        self,
        provider: Optional[BranchProtection],
        policy: Optional[Policy],
        reason: Optional[str],
        app: App,
    ) -> ProtectionState:
        if provider is None or policy is None:
            return ProtectionState("").refuse(reason or "no code host")

        if reason is not None:
            state = provider.status(policy)
            state.error = state.error or reason

            return state

        return provider.status(policy)

    def credentials(
        self, organization_id: str, app: App
    ) -> Optional[SourceCredentials]:
        creds = self.directory.credentials_for(
            organization_id, self.directory.app_host_id(organization_id, app)
        )

        return SourceCredentials(**creds.as_dict()) if creds else None

    def target(
        self, organization_id: str, app: App
    ) -> tuple[Optional[BranchProtection], Optional[Policy], Optional[str]]:
        """The host's provider, the policy for this repository, and why nothing may be applied (None when it may)."""
        self.fix = None
        creds = self.credentials(organization_id, app)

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
            acting, reason = self.github_access(repo)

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
        extra = self._ci_contexts(organization_id, app, provider)
        policy = Policy(
            branches=branches,
            checks=tuple(dict.fromkeys(declared + spec.checks + extra)),
            identity=identity if creds.kind == "github" else provider.identity(),
        )

        return provider, policy, reason

    def github_app(self) -> Optional[GithubApp]:
        key = self.directory.app_key("github")

        return GithubApp.of(key) if key else None

    def github_access(
        self, repo: str
    ) -> tuple[Optional[tuple[str, Identity]], Optional[str]]:
        """The installation token and identity of the organization's GitHub App on `repo`, or why the platform cannot act as it there."""
        github = self.github_app()

        if github is None:
            if self.directory.oauth_app("github") is None:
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
    ) -> tuple[tuple[str, ...], tuple[str, ...], Optional[str]]:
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
            checks = ci_checks(reader, repo, source, creds.kind) if source else ()
        except ActionPlatformError as e:
            return spec.branches, (), f"cannot read {repo} on {creds.kind}: {e}"

        return branches, checks, None

    def _ci_contexts(
        self, organization_id: str, app: App, provider: BranchProtection
    ) -> tuple[str, ...]:
        if not app.ci_host_id:
            return ()

        host = self.directory.ci_host(organization_id, app.ci_host_id)

        if host is None or not host.base_url:
            return ()

        return provider.contexts(host.base_url)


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
            target.write_text(text)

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
