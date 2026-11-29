"""What the stable branch has that develop lacks, for a repository the platform knows through its code host."""

from __future__ import annotations

import logging
import subprocess
from collections.abc import Callable

from action_platform.abc.source_host import ReadsRepository
from action_platform.core.exception import ActionPlatformError
from action_platform.core.flow.gitflow import Missing
from action_platform.core.flow.sync import Survey, listed, survey_through
from app.schemas import SourceCredentials
from app.services.workspace import git_auth as auth

log = logging.getLogger(__name__)


def survey(
    reader: ReadsRepository,
    repo: str,
    url: str,
    credentials: SourceCredentials | None,
    base: str,
    stable: str,
) -> Survey:
    """What `stable` has that `base` lacks, on a blobless clone when the host's compare lists anything; the compare alone when the clone fails."""
    try:
        with auth.git_auth(credentials):
            return survey_through(reader, repo, url, base, stable)
    except (ActionPlatformError, OSError, subprocess.CalledProcessError) as e:
        log.info("back-merge survey of %s fell back to the compare: %s", repo, e)

        return Survey(listed(reader, repo, base, stable), [])


def behind_on_host(
    reader: ReadsRepository,
    repo: str,
    url: str,
    credentials: SourceCredentials | None,
) -> Callable[[str, str], list[Missing]]:
    return lambda base, stable: (
        survey(reader, repo, url, credentials, base, stable).missing
    )
