from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.core.db.models import AiResult
from app.core.shared.clock import now
from app.core.shared.ids import new_id


class AiResultStore:
    """One row per answer a provider gave: what it was asked (digest, prompt version, model) and what came back."""

    def __init__(self, db: DbSession) -> None:
        self.db = db

    def reusable(
        self,
        organization_id: str,
        task: str,
        digest: str,
        prompt_version: str,
        model: str,
    ) -> AiResult | None:
        return self.db.scalar(
            select(AiResult)
            .where(
                AiResult.organization_id == organization_id,
                AiResult.task == task,
                AiResult.digest == digest,
                AiResult.prompt_version == prompt_version,
                AiResult.model == model,
            )
            .order_by(AiResult.created_at.desc())
            .limit(1)
        )

    def add(
        self,
        organization_id: str,
        app_id: str | None,
        job_id: str | None,
        user_id: str | None,
        outcome: dict[str, Any],
    ) -> AiResult:
        usage = outcome.get("usage") or {}
        row = AiResult(
            id=new_id(),
            organization_id=organization_id,
            app_id=app_id,
            job_id=job_id,
            task=outcome["task"],
            digest=outcome["digest"],
            prompt_version=outcome["prompt_version"],
            provider=outcome["provider"],
            model=outcome["model"],
            output=json.dumps(outcome, sort_keys=True),
            dropped=json.dumps(outcome.get("dropped") or []),
            input_tokens=int(usage.get("input_tokens") or 0),
            output_tokens=int(usage.get("output_tokens") or 0),
            created_by=user_id,
            created_at=now(),
        )
        self.db.add(row)
        self.db.flush()

        return row

    @staticmethod
    def outcome_of(row: AiResult) -> dict[str, Any]:
        return json.loads(row.output or "{}")
