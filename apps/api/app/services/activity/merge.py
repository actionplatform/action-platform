"""App › Activity: merge a pull request through the code host's API, gated on its CI, reviews, draft flag and git-flow, with the method `[gitflow.merge]` gives its branch kind — no clone. The release flow merges its release pull request through it too."""

from dataclasses import asdict

from action_platform.abc.source_host import (
    CreatesBranches,
    DeletesMergedHeads,
    MergesPullRequests,
    ReadsRepository,
)
from action_platform.core.exception import ConfigError
from action_platform.core.files import CONFIG_FILE
from action_platform.core.flow import gitflow as rules
from action_platform.core.flow.hosted.merge import MergePlan, plan
from action_platform.providers.source import build_source_host
from app.core.errors import Conflict, Invalid
from app.core.shared.urls import GitUrl
from app.repositories.configuration.config_store import ConfigStore
from app.repositories.workspace.registry import Registry
from app.schemas import MergeRequest, SourceCredentials
from app.services.workspace.host import host_refs


class PullRequestMoved(Conflict):
    pass


class MergeService:
    def __init__(self, registry: Registry, configs: ConfigStore | None = None) -> None:
        self.registry = registry
        self.configs = configs or ConfigStore(registry.store.database)

    def plan(
        self, id: str, number: int, credentials: SourceCredentials | None
    ) -> tuple[MergePlan, MergesPullRequests, str]:
        entry = self.registry.get(id)
        repo = GitUrl(entry.url).path if entry.url else None

        if not repo or credentials is None or not credentials.token:
            raise Invalid(
                f"{entry.name} has no code host credentials: connect its host under Settings › Hosts"
            )

        try:
            host = build_source_host(
                credentials.kind,
                repo,
                base_url=credentials.base_url,
                token=credentials.token,
                username=credentials.username,
            )
        except ConfigError as e:
            raise Invalid(str(e)) from e

        if not (
            isinstance(host, MergesPullRequests) and isinstance(host, ReadsRepository)
        ):
            raise Invalid(
                f"the platform does not merge pull requests on {credentials.kind}: merge #{number} on the code host"
            )

        pr = host.pull_request(repo, number)
        config = self.configs.config_text(id, host.file(repo, pr.base, CONFIG_FILE))

        try:
            methods = config.merge_methods
        except ConfigError as e:
            raise Invalid(str(e)) from e

        return (
            plan(
                host,
                repo,
                pr,
                host_refs(entry.url, credentials),
                methods,
                config.ci_required,
            ),
            host,
            repo,
        )

    def merge(
        self,
        id: str,
        body: MergeRequest,
        sha: str | None = None,
        base: str | None = None,
    ) -> dict:
        """`sha` and `base`, when given, are the head commit and the target the merge may land; a pull request that moved off them is refused with `PullRequestMoved`."""
        found, host, repo = self.plan(id, body.number, body.credentials)
        result = {
            **asdict(found),
            "ok": found.ok,
            "dry_run": body.dry_run,
            "merged": False,
            "merge_sha": None,
        }

        if body.dry_run:
            return result

        if not found.ok:
            raise Conflict(
                f"#{found.number} cannot be merged: " + "; ".join(found.problems)
            )

        if sha and found.sha != sha:
            raise PullRequestMoved(
                f"the head of #{found.number} is {found.sha[:7]} now, not {sha[:7]}"
            )

        if base and found.base != base:
            raise PullRequestMoved(
                f"#{found.number} targets {found.base} now, not {base}"
            )

        if found.keep_head and isinstance(host, DeletesMergedHeads):
            host.keep_merged_heads()

        ref = host.merge_pull_request(repo, found.number, found.method, found.sha)
        notes = result["notes"] + self._keep_head(id, found, host, body.credentials)

        return {**result, "notes": notes, "merged": True, "merge_sha": ref.sha}

    def _keep_head(
        self,
        id: str,
        found: MergePlan,
        host: MergesPullRequests,
        credentials: SourceCredentials | None,
    ) -> list[str]:
        """A long-lived head the code host deleted on merge is recreated at the commit it pointed to."""
        if found.head not in rules.current().protected:
            return []

        entry = self.registry.get(id)

        if found.head in host_refs(entry.url, credentials).branches:
            return []

        if not isinstance(host, CreatesBranches):
            return [
                f"the code host deleted {found.head} on merge and the platform cannot recreate it on {credentials.kind if credentials else 'this host'}: recreate {found.head} at {found.sha[:12]}"
            ]

        host.create_branch(found.head, found.sha)

        return [
            f"the code host deleted {found.head} on merge: restored it at {found.sha[:12]}"
        ]
