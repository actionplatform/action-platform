"""Hub versions and installs: immutable published content of an item, and who installed it where."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    event,
    func,
    inspect,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.modules.hub.models.schema import SCHEMA
from app.shared.db import KEY, SHORT, Base, now

MUTABLE = frozenset({"yanked_at"})


class ImmutableVersion(ValueError):
    pass


class HubVersion(Base):
    """`targets` is a JSON list, `manifest` and `quality_report` JSON objects; only `yanked_at` changes after creation."""

    __tablename__ = "hub_version"
    __table_args__ = (
        UniqueConstraint("item_id", "version", name="uq_hub_version"),
        Index("ix_hub_version_blob", "blob_sha256"),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    item_id: Mapped[str] = mapped_column(
        KEY, ForeignKey(f"{SCHEMA}.hub_item.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[str] = mapped_column(SHORT, nullable=False)
    changelog: Mapped[str] = mapped_column(Text, nullable=False, default="")
    targets: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    manifest: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    blob_sha256: Mapped[str] = mapped_column(
        String(64), ForeignKey(f"{SCHEMA}.hub_blob.sha256"), nullable=False
    )
    size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    quality_score: Mapped[int | None] = mapped_column(Integer)
    quality_report: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    ruleset_version: Mapped[str | None] = mapped_column(SHORT)
    created_by: Mapped[str | None] = mapped_column(KEY)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )
    yanked_at: Mapped[datetime | None] = mapped_column(DateTime)


class HubInstall(Base):
    __tablename__ = "hub_install"
    __table_args__ = (
        Index("ix_hub_install_version", "item_version_id"),
        {"schema": SCHEMA},
    )

    id: Mapped[str] = mapped_column(KEY, primary_key=True)
    item_version_id: Mapped[str] = mapped_column(
        KEY, ForeignKey(f"{SCHEMA}.hub_version.id", ondelete="CASCADE"), nullable=False
    )
    target: Mapped[str] = mapped_column(SHORT, nullable=False)
    installed_by: Mapped[str | None] = mapped_column(KEY)
    installed_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now, server_default=func.now()
    )


@event.listens_for(HubVersion, "before_update")
def _immutable(_mapper, _connection, target: HubVersion) -> None:
    state = inspect(target)
    changed = {attr.key for attr in state.attrs if attr.history.has_changes()} - MUTABLE

    if changed:
        raise ImmutableVersion(
            f"hub version is immutable: {', '.join(sorted(changed))}"
        )
