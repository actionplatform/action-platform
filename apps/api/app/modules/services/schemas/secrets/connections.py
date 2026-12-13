"""The organization's secret connections and the backends installed plugins provide. No body carries a value or a key."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import UtcDateTime
from app.schemas.integrations import PluginOption

Text = Field(default="", max_length=512)


class BackendView(BaseModel):
    """`options` is the connect form the backend declares; `{issuer}` and `{organization}` in an action are left for the client to fill."""

    slug: str
    name: str
    package: str
    options: list[PluginOption] = []


class ConnectionRequest(BaseModel):
    """`plugin` is a backend from `backends`; `options` the plugin's other settings, none of them secret. Without `name` the connection takes the backend's. The first connection, or one sent with `default`, becomes the default."""

    plugin: str = Field(min_length=1, max_length=120)
    name: str = Field(default="", max_length=120)
    account: str = Text
    region: str = Text
    role: str = Text
    options: dict[str, str] = {}
    default: bool = False


class ConnectionChange(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    account: str | None = Field(default=None, max_length=512)
    region: str | None = Field(default=None, max_length=512)
    role: str | None = Field(default=None, max_length=512)
    options: dict[str, str] | None = None


class ConnectionView(BaseModel):
    id: str
    plugin: str
    name: str
    account: str
    region: str
    role: str
    options: dict[str, str]
    is_default: bool
    state: str
    detail: str
    checked_at: datetime | None
    created_at: UtcDateTime
    updated_at: UtcDateTime


class Connections(BaseModel):
    items: list[ConnectionView]
    backends: list[BackendView]


class CheckStep(BaseModel):
    step: str
    ok: bool


class ConnectionTest(BaseModel):
    status: str
    detail: str
    steps: list[CheckStep]
    connection: ConnectionView
