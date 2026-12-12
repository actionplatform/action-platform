import logging
from collections.abc import Iterator
from contextlib import contextmanager

from action_platform.core.flow.local import git
from action_platform.core.flow.local.repository import Repository
from action_platform.core.flow.workflow import Branch
from action_platform.core.wiring import wired
from app.core.errors import Conflict, Invalid, NotFound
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
        """A git-flow branch started from the latest base on a clean clone; pending edits stay pending and are written on top of the new branch."""
        with (
            auth.git_auth(body.credentials),
            self._repo(id, ensure=False, drafts=False) as repo,
        ):
            flow = wired.gitflow(repo)
            planned = flow.plan_branch(body.kind, body.code, body.slug)

            if repo.remote_branch_exists(planned.name):
                branch = Branch(name=planned.name, base=planned.base, pushed=True)
            else:
                branch = flow.start(body.kind, body.code, body.slug, push=True)

        result = {"branch": branch.name, "base": branch.base, "pushed": True}
        warning = self._record(id, branch.name)

        if warning:
            result["warning"] = warning

        return result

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
