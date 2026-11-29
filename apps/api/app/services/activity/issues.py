"""App › Activity: open an issue on the app's code host through its API, so the branch that fixes it starts from its number — no clone."""

from action_platform.abc.source_host import CreatesIssues
from action_platform.core.exception import ConfigError
from action_platform.providers.source import build_source_host
from app.core.errors import Invalid
from app.core.shared.urls import GitUrl
from app.repositories.workspace.registry import Registry
from app.schemas import NewIssueRequest


class IssueService:
    def __init__(self, registry: Registry) -> None:
        self.registry = registry

    def create(self, id: str, body: NewIssueRequest) -> dict:
        entry = self.registry.get(id)
        repo = GitUrl(entry.url).path if entry.url else None
        credentials = body.credentials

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

        if not isinstance(host, CreatesIssues):
            raise Invalid(
                f"the platform does not open issues on {credentials.kind}: open it in the tracker {entry.name} uses"
            )

        ref = host.create_issue(repo, body.title, body.body, body.labels)

        return {"number": ref.number, "url": ref.url}
