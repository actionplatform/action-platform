"""Action Platform built-in providers.

- `source`: GitHub, GitLab, Bitbucket, generic git — repositories, releases, pull requests.
- `ci`: GitHub Actions, GitLab CI, Bitbucket Pipelines — the runs of an app's job; a CI server of its own comes from its plugin.
- `deploy`: PyPI, npm, container registries — targets someone else publishes to, verified by the platform.
- `access`: GitHub — members, teams and repository permissions of an organization, for service access.
- `secrets`: AWS SSM Parameter Store — where an organization's secret values live.
- deploy targets and CI runners are discovered through entry points (see core.module).
"""

from action_platform.providers.source.github import SourceGithub

__all__ = ["SourceGithub"]
