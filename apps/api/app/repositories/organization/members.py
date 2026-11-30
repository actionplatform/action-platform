"""The role a user holds in an organization."""

from __future__ import annotations

from sqlalchemy import select

from action_platform.core.access import normalize_role
from app.core.db.models import Member
from app.repositories.base import DirectoryBase


class MembersReads(DirectoryBase):
    def role_in(self, user_id: str, organization_id: str) -> str | None:
        return normalize_role(
            self.db.scalar(
                select(Member.role).where(
                    Member.user_id == user_id, Member.organization_id == organization_id
                )
            )
        )
