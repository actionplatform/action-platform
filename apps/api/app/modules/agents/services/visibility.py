"""Who sees a project's agent sessions: one pure rule, asked on every list, read and timeline."""

from __future__ import annotations

from dataclasses import dataclass

PROJECT = "project"
MAINTAINERS = "maintainers"
OWNER = "owner"
LEVELS = (PROJECT, MAINTAINERS, OWNER)


@dataclass(frozen=True)
class Lens:
    """The project's visibility seen by one viewer who already sees the project; a maintainer is anyone with `project.manage`."""

    visibility: str
    viewer_id: str
    maintainer: bool

    def sees(self, actor_id: str | None) -> bool:
        """Whether the viewer sees a session opened by `actor_id`."""
        if self.visibility == PROJECT or self.maintainer:
            return True

        if self.visibility == OWNER:
            return actor_id is not None and actor_id == self.viewer_id

        return False

    @property
    def sees_all(self) -> bool:
        return self.visibility == PROJECT or self.maintainer

    @property
    def sees_none(self) -> bool:
        return self.visibility == MAINTAINERS and not self.maintainer

    @property
    def only(self) -> str | None:
        """The one person whose sessions the viewer sees, None when they see every person's."""
        if self.visibility == OWNER and not self.maintainer:
            return self.viewer_id

        return None
