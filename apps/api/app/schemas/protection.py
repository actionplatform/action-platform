"""Git-flow enforced on the code host: each rule's state, the app's setting and the organization's default."""

from pydantic import BaseModel

from app.schemas.common import UtcDateTime


class ProtectionRule(BaseModel):
    rule: str
    label: str
    mode: str
    detail: str = ""


class ProtectionFix(BaseModel):
    label: str
    url: str


class ProtectionState(BaseModel):
    host: str
    active: bool
    branches: list[str] = []
    checks: list[str] = []
    rules: list[ProtectionRule] = []
    drift: list[str] = []
    error: str | None = None
    changed_by: str | None = None
    bypass: str | None = None
    fix: ProtectionFix | None = None
    unavailable: str | None = None


class Protection(BaseModel):
    enforce: bool
    source: str
    organization_default: bool
    branches: list[str] = []
    state: ProtectionState | None = None
    checked_at: UtcDateTime | None = None
    applied_at: UtcDateTime | None = None
    job_id: str | None = None


class ProtectionRequest(BaseModel):
    enforce: bool | None = None


class ProtectionDefault(BaseModel):
    enforce: bool
