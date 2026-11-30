"""The freeze windows the caller sees."""

from __future__ import annotations

from action_platform.remote.resources.base import Resource, _as
from action_platform.remote.schemas import Freezes


class FreezesAPI(Resource):
    def freezes(self, organization: str | None = None) -> Freezes:
        return _as(Freezes, self._call("GET", "freezes", None, organization))
