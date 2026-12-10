"""What the hub refuses beyond the shared service errors."""

from __future__ import annotations

from typing import Any

from app.core.errors import Conflict, ServiceError, Unprocessable


class TooLarge(ServiceError):
    status = 413
    code = "hub_too_large"


class QuotaExceeded(Conflict):
    code = "hub_quota"


class Yanked(Conflict):
    code = "hub_yanked"


class QualityRejected(Unprocessable):
    """The quality gate refused the package; `report` is the lint report."""

    code = "hub_quality"

    def __init__(self, message: str, report: dict[str, Any]) -> None:
        super().__init__(message)
        self.report = report
