"""Adoption: bringing a project's apps onto the platform in one run — where each stands, the plans, the install pull requests."""

from app.services.projects.adoption.ai import TASK as AI_TASK
from app.services.projects.adoption.install import BulkInstall, InstallOptions
from app.services.projects.adoption.prompt import (
    AdoptionPrompt,
    latest_plan,
    plan_of,
)
from app.services.projects.adoption.service import JOB_KIND, Adoption

__all__ = [
    "AI_TASK",
    "JOB_KIND",
    "Adoption",
    "AdoptionPrompt",
    "BulkInstall",
    "InstallOptions",
    "latest_plan",
    "plan_of",
]
