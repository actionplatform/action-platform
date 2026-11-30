"""Jobs: the finished ones the retention sweep forgets, and the apps with jobs of a kind."""

from app.repositories.jobs.apps import JobApps
from app.repositories.jobs.retention import JobRetention

__all__ = ["JobApps", "JobRetention"]
