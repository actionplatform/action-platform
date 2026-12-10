"""App › Activity: push a branch committed outside the platform — the caller's commits arrive as a git bundle, the platform checks git-flow on them in a temporary clone and pushes with its own credentials for the code host, as a job with the caller as its author."""

from __future__ import annotations

import base64
import binascii
import tempfile
from pathlib import Path

from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow import gitflow
from action_platform.core.flow.local.git import BadRef, check_ref
from action_platform.core.flow.local.repository import Repository
from action_platform.core.flow.workflow import MAX_BUNDLE_BYTES
from action_platform.core.wiring import wired
from app.core.errors import Invalid
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.workspace.registry import Registry
from app.schemas import PushBranchRequest
from app.services.workspace import git_auth as auth
from app.services.workspace.snapshot import SnapshotService


class PushService:
    def __init__(self, registry: Registry, configs: ConfigStore | None = None) -> None:
        self.registry = registry
        self.configs = configs or ConfigStore(registry.store.database)

    def push(self, id: str, body: PushBranchRequest) -> dict:
        entry = self.registry.get(id)

        if not entry.url or body.credentials is None or not body.credentials.token:
            raise Invalid(
                f"{entry.name} has no code host credentials: connect its host under Settings › Hosts"
            )

        try:
            branch = check_ref(body.branch)
        except BadRef as e:
            raise Invalid(str(e)) from e

        if branch in gitflow.current().protected:
            raise Invalid(
                f"'{branch}' is a protected branch: push a git-flow branch and open a pull request"
            )

        data = _decoded(body.bundle)

        with (
            tempfile.TemporaryDirectory(prefix="ap-push-") as tmp,
            auth.git_auth(body.credentials),
        ):
            bundle = Path(tmp) / "push.bundle"
            bundle.write_bytes(data)
            root = Path(tmp) / "repo"
            repo = Repository.clone(entry.url, root, blobless=True)

            try:
                heads = repo.bundle_heads(bundle)
            except ActionPlatformError as e:
                raise Invalid(f"not a git bundle of this repository: {e}") from e

            if heads != [f"refs/heads/{branch}"]:
                raise Invalid(
                    f"the bundle must carry refs/heads/{branch} and nothing else"
                )

            repo.fetch_bundle(bundle, branch)
            repo.checkout(branch)
            flow = wired.gitflow(repo)
            pushed = flow.push()
            result: dict = {
                "branch": pushed.branch,
                "created": pushed.created,
                "commits": pushed.commits,
                "pull_request": None,
            }

            if body.pull_request:
                config = self.configs.config(id, root)
                auth.apply(config, body.credentials)
                ref = flow.open_pr(
                    title=body.title, body=body.body, draft=body.draft, config=config
                )
                result["pull_request"] = {
                    "number": ref.number,
                    "url": ref.url,
                    "existing": ref.existing,
                    "updated": ref.updated,
                }

        self._follow(id, pushed.branch)

        return result

    def _follow(self, id: str, branch: str) -> None:
        previous = self.registry.get(id)
        before = previous.branch or previous.default_branch

        self.registry.set_branch(id, branch)

        try:
            SnapshotService(self.registry, self.configs).take(id)
        except Exception:
            self.registry.set_branch(id, before)

            raise


def _decoded(text: str) -> bytes:
    try:
        data = base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError) as e:
        raise Invalid("bundle is not base64") from e

    if len(data) > MAX_BUNDLE_BYTES:
        raise Invalid(
            f"the bundle takes {len(data) // 1024} KB, over the {MAX_BUNDLE_BYTES // 1024} KB the platform accepts"
        )

    return data
