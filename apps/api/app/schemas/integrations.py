"""Code hosts, OAuth apps, the OAuth flow, GitHub Apps."""

from typing import Any

from pydantic import BaseModel

from app.schemas.common import UtcDateTime


class HostRow(BaseModel):
    id: str
    kind: str
    name: str
    base_url: str | None = None
    username: str | None = None
    default_owner: str | None = None
    auth_kind: str
    login: str | None = None
    created_at: UtcDateTime


class AddHostRequest(BaseModel):
    kind: str
    name: str | None = ""
    token: str
    base_url: str | None = ""
    username: str | None = ""
    default_owner: str | None = ""


class HostTokenRequest(BaseModel):
    token: str


class HostOwnerRequest(BaseModel):
    owner: str


class OAuthAppRow(BaseModel):
    provider: str
    label: str
    configured: bool
    client_id: str | None = None
    base_url: str | None = None
    slug: str | None = None
    has_app_key: bool = False
    scopes: str
    callback_hint: str
    owner_avatar: str | None = None
    html_url: str | None = None
    install_new_url: str | None = None


class InstallationRow(BaseModel):
    account: str
    kind: str
    repositories: str
    administration: str
    contents: str
    actions: str
    canCreateRepos: bool
    selected: list[str] | None = None
    configureUrl: str | None = None
    installationId: str | None = None
    avatar: str | None = None
    htmlUrl: str | None = None
    targetType: str | None = None
    suspendedAt: str | None = None
    selectedTotal: int | None = None
    status: str


class InstallationsVersion(BaseModel):
    version: int


class ConnectionRow(BaseModel):
    kind: str
    label: str
    configured: bool
    connected: bool
    login: str | None = None
    base_url: str | None = None
    scopes: list[str] | None = None
    asked: list[str]
    missing: list[str]
    expires_at: UtcDateTime | None = None
    connected_at: UtcDateTime | None = None


class OAuthAppRequest(BaseModel):
    client_id: str
    client_secret: str
    base_url: str | None = ""


class OAuthStartRequest(BaseModel):
    origin: str | None = None
    return_to: str | None = "/settings"


class OAuthStarted(BaseModel):
    url: str


class OAuthCallbackRequest(BaseModel):
    origin: str | None = None
    code: str | None = None
    state: str | None = None
    installation_id: str | None = None
    error: str | None = None
    error_description: str | None = None


class OAuthFinished(BaseModel):
    return_to: str
    query: dict[str, str]


class GitHubAppManifestRequest(BaseModel):
    origin: str | None = None
    host: str
    return_to: str | None = "/settings"
    github_org: str | None = ""


class Manifest(BaseModel):
    target: str
    state: str
    manifest: dict[str, Any]


class ManifestCallbackRequest(BaseModel):
    code: str | None = None
    state: str | None = None


class PluginOption(BaseModel):
    key: str
    label: str
    kind: str = "text"
    help: str = ""
    required: bool = False
    action_label: str = ""
    action_url: str = ""
    action_copy: str = ""
    default: str = ""


class PluginRow(BaseModel):
    slug: str
    name: str = ""
    package: str = ""
    version: str = ""
    description: str = ""
    min_core: str = ""
    needs: list[str] = []
    options: list[PluginOption] = []
    error: str | None = None
    checks: bool = False
    kinds: list[str] = []
    latest: str = ""
    update_available: bool = False


class Plugins(BaseModel):
    plugins: list[PluginRow]


class ConnectionResult(BaseModel):
    plugin: str
    status: str | None = None
    detail: str = ""
    facts: dict[str, str] = {}
    checked_at: UtcDateTime | None = None


class ConnectionFixPromptView(BaseModel):
    markdown: str


class PluginOptions(BaseModel):
    options: dict[str, Any]
    secrets: list[str] = []


class WebhookInfo(BaseModel):
    url: str
    configured: bool
    kind: str
    shared: bool = False


class WebhookSecret(BaseModel):
    url: str
    secret: str
    kind: str
    shared_with: int = 0
    previous_valid_until: UtcDateTime | None = None


class WebhookReceived(BaseModel):
    event: str
    repo: str | None = None
    queued: list[str] = []
