"""Hub blobs: version content addressed by its sha256, stored once however many versions share it."""

from sqlalchemy import BigInteger, LargeBinary, String
from sqlalchemy.orm import Mapped, deferred, mapped_column

from app.modules.hub.models.schema import SCHEMA
from app.shared.db import Base


class HubBlob(Base):
    """`content` is deferred: loading a blob row reads only its digest and size."""

    __tablename__ = "hub_blob"
    __table_args__ = ({"schema": SCHEMA},)

    sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    content: Mapped[bytes] = deferred(mapped_column(LargeBinary, nullable=False))
