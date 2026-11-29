"""Briefs: the Markdown a screen's Copy prompt hands to any coding agent, built the same way for every screen."""

from app.services.briefs.brief import Brief, compact, day, fence, plural
from app.services.briefs.clients import MIN_CLIENT_VERSION
from app.services.briefs.repo import Repo, repo_for, repo_of

__all__ = [
    "MIN_CLIENT_VERSION",
    "Brief",
    "Repo",
    "compact",
    "day",
    "fence",
    "plural",
    "repo_for",
    "repo_of",
]
