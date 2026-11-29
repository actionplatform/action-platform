"""Where an app's code lives for a brief: its repository URL, its default branch and the integration branch a change starts from."""

from __future__ import annotations

import json
from dataclasses import dataclass

from action_platform.core.flow import gitflow
from app.core.db.models import App, AppSnapshot, RegistryEntry


@dataclass
class Repo:
    url: str
    default: str
    base: str
    develop: bool


def repo_of(db, app: App, rules: gitflow.Rules, head: str = "bugfix/0") -> Repo:
    return repo_for(db, app.registry_id, rules, head)


def repo_for(
    db, registry_id: str, rules: gitflow.Rules, head: str = "bugfix/0"
) -> Repo:
    entry = db.get(RegistryEntry, registry_id)
    snapshot = db.get(AppSnapshot, registry_id)
    branches = (
        {
            b.get("name")
            for b in (json.loads(snapshot.data).get("branches") or [])
            if isinstance(b, dict)
        }
        if snapshot
        else set()
    )
    default = (entry.default_branch if entry else "") or "main"
    develop = "develop" in branches
    base = next(iter(rules.allowed_targets(head, default, develop)), default)

    return Repo(
        url=entry.url if entry else "", default=default, base=base, develop=develop
    )
