"""Feedback about the platform, filed as an issue on its repository."""

from __future__ import annotations

from action_platform.remote.resources.base import Resource, _as
from action_platform.remote.schemas import FeedbackSent


class FeedbackAPI(Resource):
    def feedback_send(self, body: dict) -> FeedbackSent:
        return _as(FeedbackSent, self._call("POST", "feedback", body))
