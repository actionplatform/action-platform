from __future__ import annotations

from app.core.shared.clock import now
from app.modules.services.models.secrets import RuntimeTokenAddress
from app.shared.db import DbSession


class TokenAddressStore:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def seen(self, token_id: str, address: str) -> bool:
        """Note a read of the token from `address`; True when the token was never read from it before."""
        moment = now()
        row = self.db.get(RuntimeTokenAddress, (token_id, address))

        if row is not None:
            row.last_seen_at = moment
            self.db.flush()

            return False

        self.db.add(
            RuntimeTokenAddress(
                token_id=token_id,
                address=address,
                first_seen_at=moment,
                last_seen_at=moment,
            )
        )
        self.db.flush()

        return True
