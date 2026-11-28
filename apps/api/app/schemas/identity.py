"""Identity tokens the platform signs."""

from pydantic import BaseModel


class IdentityTokenRequest(BaseModel):
    audience: str
    project_id: str | None = None
    app_id: str | None = None


class IdentityToken(BaseModel):
    token: str
    subject: str
    audience: str
    expires_in: int
    issuer: str
