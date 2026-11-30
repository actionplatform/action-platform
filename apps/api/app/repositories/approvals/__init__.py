"""Approvals: the policies of an organization and its projects, the people they resolve to, and the requests waiting for a decision."""

from app.repositories.approvals.policies import PeopleReads, PolicyStore

__all__ = ["PeopleReads", "PolicyStore"]
