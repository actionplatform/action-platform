import logging
from collections.abc import Iterator
from contextlib import contextmanager

from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow.local import git
from action_platform.core.flow.local.repository import Repository
from action_platform.core.flow.workflow import Branch, branch_name
from action_platform.core.wiring import wired
from app.core.errors import Conflict, Invalid, NotFound, ServiceError, Upstream
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.workspace.registry import Registry
from app.schemas import (
    MergeRequest,
    NewIssueRequest,
    PullRequestRequest,
    PushBranchRequest,
    StartBranchRequest,
)
from app.services.activity.issues import IssueService
from app.services.activity.merge import MergeService
from app.services.activity.push import PushService
from app.services.workspace import Workspaces, git_auth as auth
from app.services.workspace.host import host_refs
from app.services.workspace.snapshot import SnapshotService

log = logging.getLogger(__name__)


def _reason(error: Exception) -> str:
    stderr = getattr(error, "stderr", None)

    return (stderr.strip() if isinstance(stderr, str) else "") or str(error)


class FlowService:
    def __init__(self, registry: Registry, configs: ConfigStore | None = None) -> None:
        self.registry = registry
        self.configs = configs or ConfigStore(registry.store.database)

    @contextmanager
    def _repo(
        self, id: str, ensure: bool = True, drafts: bool = True
    ) -> Iterator[Repository]:
        with Workspaces(self.registry).scratch(id, ensure, drafts) as (_, root):
            yield Repository(root)

    def start_branch(self, id: str, body: StartBranchRequest) -> dict:
        """A git-flow branch started from the latest base on a clean clone; pending edits stay pending and are written on top of the new branch. A failure once the branch is on the host answers the branch with a warning; one before it says nothing was pushed."""
        with auth.git_auth(body.credentials):
            name = branch_name(body.kind, body.code, body.slug)
            planned: list[Branch] = []

            try:
                branch = self._start(id, body, planned)
            except ServiceError:
                raise
            except Exception as e:
                if not self._on_host(id, name):
                    if isinstance(e, ActionPlatformError):
                        raise

                    raise Upstream(
                        f"branch {name} was not created on the host, nothing was pushed: {_reason(e)}"
                    ) from e

                log.warning("branch %s of %s was pushed, then failed: %s", name, id, e)
                failed = f"branch {name} exists on the host, but starting it failed after the push: {_reason(e)}"
                recorded = self._record(id, name)

                return {
                    "branch": name,
                    "base": planned[0].base if planned else "",
                    "pushed": True,
                    "warning": f"{failed}; {recorded}" if recorded else failed,
                }

        result = {"branch": branch.name, "base": branch.base, "pushed": True}
        warning = self._record(id, branch.name)

        if warning:
            result["warning"] = warning

        return result

    def _start(
        self, id: str, body: StartBranchRequest, planned: list[Branch]
    ) -> Branch:
        with self._repo(id, ensure=False, drafts=False) as repo:
            flow = wired.gitflow(repo)
            plan = flow.plan_branch(body.kind, body.code, body.slug)
            planned.append(plan)

            if repo.remote_branch_exists(plan.name):
                return Branch(name=plan.name, base=plan.base, pushed=True)

            return flow.start(body.kind, body.code, body.slug, push=True)

    def _on_host(self, id: str, name: str) -> bool:
        try:
            return name in host_refs(self.registry.get(id).url, auth.current()).branches
        except Exception:
            log.warning("could not list the branches of %s", id, exc_info=True)

            return False

    def _record(self, id: str, branch: str) -> str | None:
        """Point the app at `branch` and refresh its snapshot; a failure here must not hide a branch that already exists on the host."""
        try:
            self.registry.set_branch(id, branch)
            self._snapshot(id)
        except Exception as e:
            log.warning(
                "branch %s of %s was pushed but not recorded: %s", branch, id, e
            )

            return f"branch {branch} exists on the host, but the platform could not record it: {e}"

        return None

    def _snapshot(self, id: str) -> None:
        SnapshotService(self.registry, self.configs).take(id)

    def plan_branch(self, id: str, kind: str, code: str, slug: str | None) -> dict:
        with self._repo(id) as repo:
            branch = wired.gitflow(repo).plan_branch(kind, code or "code", slug)

        return {"branch": branch.name, "base": branch.base, "pushed": False}

    def checkout(self, id: str, branch: str) -> dict:
        try:
            git.check_ref(branch)
        except git.BadRef as e:
            raise Invalid(str(e)) from e

        if self.registry.drafts.paths(id):
            raise Conflict("commit or discard the pending changes first")

        entry = self.registry.get(id)

        if branch not in host_refs(entry.url, auth.current()).branches:
            raise NotFound(f"branch {branch} does not exist on the remote")

        self.registry.set_branch(id, branch)
        self._snapshot(id)

        return {"branch": branch}

    def propose_pr(self, id: str, base: str | None, title: str | None) -> dict:
        with self._repo(id) as repo:
            proposal = wired.gitflow(repo).propose(base=base, title=title)

        return {
            "head": proposal.head,
            "base": proposal.base,
            "title": proposal.title,
            "body": proposal.body,
            "commits": proposal.commits,
        }

    def open_pr(self, id: str, body: PullRequestRequest) -> dict:
        with auth.git_auth(body.credentials), self._repo(id) as repo:
            config = self.configs.config(id, repo.path)
            auth.apply(config, body.credentials)
            ref = wired.gitflow(repo).open_pr(
                base=body.base,
                title=body.title,
                body=body.body,
                draft=body.draft,
                config=config,
            )

        return {"number": ref.number, "url": ref.url}

    def merge_pr(self, id: str, body: MergeRequest) -> dict:
        return MergeService(self.registry, self.configs).merge(id, body)

    def create_issue(self, id: str, body: NewIssueRequest) -> dict:
        return IssueService(self.registry).create(id, body)

    def push(self, id: str, body: PushBranchRequest) -> dict:
        return PushService(self.registry, self.configs).push(id, body)
