"""HTTP client for a hosted Action Platform (apps/web at `server`).

Every call goes to `/api/v1/...` on the web app, which checks the bearer
token and forwards to the Python API running next to it. Answers come back
as the models in `remote.schemas`, the same ones the MCP tools declare.
"""

from __future__ import annotations

import getpass
import http.client
import json
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from functools import lru_cache
from typing import Any, Optional, Union

from pydantic import TypeAdapter

from action_platform import __version__
from action_platform.core import destination
from action_platform.core.exception import ActionPlatformError
from action_platform.core.service_access.models import Audit, Plan, Who
from action_platform.providers.access.github.models import BranchProtection, OrgSettings
from action_platform.remote.credentials import Credentials, load, save
from action_platform.remote.schemas import (
    AppAdded,
    AppDetail,
    AppEntry,
    AppRow,
    BranchRow,
    BranchStarted,
    CheckedOut,
    Commit,
    AppHost,
    CiHostRow,
    CiHostTest,
    CiLink,
    CiRuns,
    CiStarted,
    Committed,
    ConfigurationChanged,
    Created,
    DeployResult,
    DeploymentRow,
    Deployments,
    Diagnosis,
    GitflowReport,
    HostRow,
    ImportOrganizations,
    ImportPreview,
    Initialized,
    InvitationRow,
    Job,
    JobLogs,
    JobQueued,
    ManifestText,
    Matrix,
    Me,
    MemberRow,
    Ok,
    OrganizationRow,
    PluginOptions,
    ProjectRow,
    Protection,
    PullRequestOpened,
    PullRequestPlan,
    ReadinessQueued,
    ReadinessRow,
    ReleasePreview,
    ReleaseRow,
    Removed,
    Scopes,
    TeamRow,
    Version,
)

CLIENT_ID = "action-platform-cli"
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"
MAX_POLL_FAILURES = 5
JOB_FINISHED = ("done", "failed")
JOB_POLL_SECONDS = 3.0
JOB_WAIT_SECONDS = 900.0
REQUEST_SECONDS = 60.0
INIT_SECONDS = 600.0


TOKEN_RE = re.compile(r"[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}")


def redact(text: str) -> str:
    """Never echo a bearer token that a proxy or an upstream error happened to reflect."""
    return TOKEN_RE.sub("[redacted]", text)


class RemoteError(ActionPlatformError):
    """An HTTP error from the platform: `detail` is the human message, `code` the machine one when the server sends both (OAuth's `error` + `error_description`)."""

    def __init__(self, status: int, detail: str, code: str | None = None) -> None:
        super().__init__(f"{status}: {detail}")
        self.status = status
        self.detail = detail
        self.code = code or detail


def _request(
    method: str,
    url: str,
    body: Optional[dict] = None,
    token: Optional[str] = None,
    timeout: float = REQUEST_SECONDS,
    client: Optional[str] = None,
    organization: Optional[str] = None,
) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    headers = {
        "accept": "application/json",
        "user-agent": f"action-platform/{__version__}",
    }

    if client:
        headers["x-action-platform-client"] = client[:80]

    if data is not None:
        headers["content-type"] = "application/json"

    if token:
        headers["authorization"] = f"Bearer {token}"

    if organization:
        headers["x-organization"] = organization

    req = urllib.request.Request(url, data=data, method=method, headers=headers)

    try:
        with destination.urlopen(req, timeout=timeout) as res:
            raw = res.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            payload = json.loads(raw)
        except ValueError:
            payload = {"detail": raw.decode(errors="replace") or e.reason}
        if not isinstance(payload, dict):
            payload = {"detail": str(payload)}
        detail = redact(
            str(
                payload.get("detail")
                or payload.get("error_description")
                or payload.get("error")
                or payload
            )
        )
        code = payload.get("error") if isinstance(payload.get("error"), str) else None
        raise RemoteError(e.code, str(detail), code) from e
    except urllib.error.URLError as e:
        raise ActionPlatformError(f"cannot reach {url}: {e.reason}") from e
    except (OSError, http.client.HTTPException) as e:
        raise ActionPlatformError(
            f"no answer from {url}: {str(e) or type(e).__name__}"
        ) from e


def _segment(value: str) -> str:
    return urllib.parse.quote(value, safe="")


def _flag(value: bool) -> str:
    return "true" if value else "false"


@lru_cache(maxsize=None)
def _adapter(kind: Any) -> TypeAdapter:
    return TypeAdapter(kind)


def _as(kind: Any, payload: Any) -> Any:
    """The API's answer as the schema that describes it; a model names what is guaranteed and keeps the rest."""
    return _adapter(kind).validate_python(payload)


class Remote:
    """The hosted platform as seen from one client. `client` names the program driving these calls (an MCP client such as Claude Code, Codex or Cursor; the CLI otherwise) so the platform can show which apps use a token."""

    def __init__(self, server: str, token: str, client: Optional[str] = None) -> None:
        self.server = server.rstrip("/")
        self.token = token
        self.client = client or "action-platform-cli"

    @classmethod
    def from_credentials(cls, server: Optional[str] = None) -> "Remote":
        creds = load()

        if creds is None or (server and creds.server.rstrip("/") != server.rstrip("/")):
            raise ActionPlatformError(
                "not logged in: run `action-platform login "
                + (server or "https://<your-platform>")
                + "`"
            )

        return cls(creds.server, creds.token)

    def _call(
        self,
        method: str,
        path: str,
        body: Optional[dict] = None,
        organization: Optional[str] = None,
        timeout: float = REQUEST_SECONDS,
        **query: Any,
    ) -> Any:
        q = {k: v for k, v in query.items() if v is not None}
        url = f"{self.server}/api/v1/{path.lstrip('/')}"

        if q:
            url += "?" + urllib.parse.urlencode(q)

        return _request(
            method,
            url,
            body,
            self.token,
            timeout=timeout,
            client=self.client,
            organization=organization,
        )

    def apps(self, organization: Optional[str] = None) -> list[AppRow]:
        return _as(
            list[AppRow],
            self._call("GET", "projects/-/apps", None, organization=organization),
        )

    def add_app(
        self,
        project: str,
        url: str,
        install: Optional[dict] = None,
        organization: Optional[str] = None,
    ) -> AppAdded:
        return _as(
            AppAdded,
            self._call(
                "POST",
                f"projects/{project}/apps",
                {"url": url, "install": install},
                organization,
            ),
        )

    def remove_app(
        self,
        project: str,
        app: str,
        repository: bool = False,
        organization: Optional[str] = None,
    ) -> Removed:
        return _as(
            Removed,
            self._call(
                "DELETE",
                f"projects/{project}/apps/{app}",
                None,
                organization,
                repository="true" if repository else None,
            )
            or {},
        )

    def delete_project(
        self,
        project: str,
        repositories: bool = False,
        organization: Optional[str] = None,
    ) -> Removed:
        return _as(
            Removed,
            self._call(
                "DELETE",
                f"projects/{project}",
                None,
                organization,
                repositories="true" if repositories else None,
            )
            or {},
        )

    def sync_app(
        self, id: str, wait: float = JOB_WAIT_SECONDS
    ) -> Union[AppEntry, JobQueued]:
        """The sync runs as a job on the platform's worker, followed until it ends or `wait` seconds pass."""
        return self._followed(
            self._queue(f"projects/-/apps/{id}/sync", {}), AppEntry, wait
        )

    def app(self, id: str) -> AppDetail:
        return _as(AppDetail, self._call("GET", f"projects/-/apps/{id}"))

    def gitflow(self, id: str) -> GitflowReport:
        return _as(GitflowReport, self._call("GET", f"projects/-/apps/{id}/gitflow"))

    def commits(self, id: str, limit: int = 20) -> list[Commit]:
        return _as(
            list[Commit],
            self._call("GET", f"projects/-/apps/{id}/commits", limit=limit),
        )

    def branches(self, id: str) -> list[BranchRow]:
        return _as(list[BranchRow], self._call("GET", f"projects/-/apps/{id}/branches"))

    def tags(self, id: str) -> list[str]:
        return _as(list[str], self._call("GET", f"projects/-/apps/{id}/tags"))

    def release(
        self,
        id: str,
        level: str = "patch",
        dry_run: bool = True,
        branch: Optional[str] = None,
        component: Optional[str] = None,
        wait: float = JOB_WAIT_SECONDS,
    ) -> Union[ReleasePreview, JobQueued]:
        """A dry run answers inline; a release runs as a job on the platform's worker, followed until it ends or `wait` seconds pass."""
        body = {
            "level": level,
            "dry_run": dry_run,
            "branch": branch,
            "component": component,
        }

        if dry_run:
            return _as(
                ReleasePreview,
                self._call("POST", f"projects/-/apps/{id}/release", body),
            )

        return self._followed(
            self._queue(f"projects/-/apps/{id}/release", body), ReleasePreview, wait
        )

    def releases(self, id: str) -> list[ReleaseRow]:
        return _as(
            list[ReleaseRow], self._call("GET", f"projects/-/apps/{id}/versions")
        )

    def start_branch(
        self, id: str, kind: str, code: str, slug: Optional[str], push: bool
    ) -> BranchStarted:
        return _as(
            BranchStarted,
            self._call(
                "POST",
                f"projects/-/apps/{id}/branches",
                {"kind": kind, "code": code, "slug": slug, "push": push},
            ),
        )

    def checkout(self, id: str, branch: str) -> CheckedOut:
        return _as(
            CheckedOut,
            self._call("POST", f"projects/-/apps/{id}/checkout", {"branch": branch}),
        )

    def propose_pr(
        self, id: str, base: Optional[str] = None, title: Optional[str] = None
    ) -> PullRequestPlan:
        return _as(
            PullRequestPlan,
            self._call(
                "GET", f"projects/-/apps/{id}/pull-request", base=base, title=title
            ),
        )

    def open_pr(
        self,
        id: str,
        base: Optional[str],
        title: Optional[str],
        body: Optional[str],
        draft: bool,
    ) -> PullRequestOpened:
        return _as(
            PullRequestOpened,
            self._call(
                "POST",
                f"projects/-/apps/{id}/pull-request",
                {"base": base, "title": title, "body": body, "draft": draft},
            ),
        )

    def manifest(self, id: str) -> ManifestText:
        return _as(ManifestText, self._call("GET", f"projects/-/apps/{id}/manifest"))

    def write_manifest(self, id: str, content: str) -> ConfigurationChanged:
        return _as(
            ConfigurationChanged,
            self._call("PUT", f"projects/-/apps/{id}/manifest", {"content": content}),
        )

    def set_cloud(
        self, id: str, target: str, source: Optional[str] = None
    ) -> ConfigurationChanged:
        return _as(
            ConfigurationChanged,
            self._call(
                "PUT",
                f"projects/-/apps/{id}/cloud",
                {"target": target, "source": source},
            ),
        )

    def add_service(
        self,
        id: str,
        name: str,
        provider: Optional[str] = None,
        source: Optional[str] = None,
    ) -> ConfigurationChanged:
        return _as(
            ConfigurationChanged,
            self._call(
                "POST",
                f"projects/-/apps/{id}/services",
                {"name": name, "provider": provider, "source": source},
            ),
        )

    def commit(
        self,
        id: str,
        message: str,
        push: bool = False,
        branch: Optional[dict] = None,
        pull_request: bool = False,
    ) -> Committed:
        return _as(
            Committed,
            self._call(
                "POST",
                f"projects/-/apps/{id}/commit",
                {
                    "message": message,
                    "push": push,
                    "branch": branch,
                    "pull_request": pull_request,
                },
            ),
        )

    def init(
        self, project: str, body: dict, organization: Optional[str] = None
    ) -> Initialized:
        return _as(
            Initialized,
            self._call(
                "POST",
                f"projects/{project}/apps/init",
                body,
                organization,
                timeout=INIT_SECONDS,
            ),
        )

    def deploy(
        self,
        id: str,
        stage: Optional[str] = None,
        dry_run: bool = True,
        version: Optional[str] = None,
        wait: float = JOB_WAIT_SECONDS,
    ) -> Union[list[DeployResult], JobQueued]:
        """A dry run answers inline; a deploy runs as a job on the platform's worker, followed until it ends or `wait` seconds pass."""
        if dry_run:
            return _as(
                list[DeployResult],
                self._call(
                    "POST",
                    f"projects/-/apps/{id}/deploy",
                    {"stage": stage, "dry_run": True, "version": version},
                ),
            )

        return self._followed(
            self.deploy_later(id, stage, version), list[DeployResult], wait
        )

    def deploy_later(
        self, id: str, stage: Optional[str] = None, version: Optional[str] = None
    ) -> JobQueued:
        """The deploy as a job on the platform's worker; follow it with `job` and `job_logs`."""
        return self._queue(
            f"projects/-/apps/{id}/deploy",
            {"stage": stage, "dry_run": False, "version": version},
        )

    def _queue(self, path: str, body: dict) -> JobQueued:
        return _as(JobQueued, self._call("POST", path, body))

    def wait_job(self, id: str, timeout: float = JOB_WAIT_SECONDS) -> Job:
        """Job `id` once it finished, or as it stands when `timeout` seconds passed; a poll that fails is retried until then."""
        deadline = time.monotonic() + timeout

        while True:
            try:
                job = self.job(id)
            except (ActionPlatformError, OSError) as e:
                if time.monotonic() >= deadline:
                    raise ActionPlatformError(
                        f"job {id} could not be read: {e}; follow it with job_status"
                    ) from e
            else:
                if job.status in JOB_FINISHED or time.monotonic() >= deadline:
                    return job

            time.sleep(JOB_POLL_SECONDS)

    def _followed(self, queued: JobQueued, kind: Any, wait: float) -> Any:
        """The job's result as `kind` when it is done, its error raised when it failed, the queued job while it still runs."""
        job = self.wait_job(queued.job, wait)

        if job.status == "done":
            return _as(kind, job.result)

        if job.status == "failed":
            raise ActionPlatformError(job.error or f"job {job.id} failed")

        return queued.model_copy(update={"status": job.status})

    def diagnose(self, id: str, stage: Optional[str] = None) -> list[Diagnosis]:
        return _as(
            list[Diagnosis],
            self._call("GET", f"projects/-/apps/{id}/diagnose", stage=stage),
        )

    def job(self, id: str) -> Job:
        return _as(Job, self._call("GET", f"jobs/{id}"))

    def job_logs(self, id: str, after: int = 0, limit: int = 1000) -> JobLogs:
        return _as(
            JobLogs, self._call("GET", f"jobs/{id}/logs", after=after, limit=limit)
        )

    def scopes(
        self, project: str, app: str, organization: Optional[str] = None
    ) -> Scopes:
        return _as(
            Scopes,
            self._call(
                "GET", f"projects/{project}/apps/{app}/scopes", None, organization
            ),
        )

    def create_scope(
        self, project: str, app: str, body: dict, organization: Optional[str] = None
    ) -> Scopes:
        return _as(
            Scopes,
            self._call(
                "POST", f"projects/{project}/apps/{app}/scopes", body, organization
            ),
        )

    def update_scope(
        self,
        project: str,
        app: str,
        name: str,
        body: dict,
        organization: Optional[str] = None,
    ) -> Scopes:
        return _as(
            Scopes,
            self._call(
                "PUT",
                f"projects/{project}/apps/{app}/scopes/{name}",
                body,
                organization,
            ),
        )

    def delete_scope(
        self, project: str, app: str, name: str, organization: Optional[str] = None
    ) -> Scopes:
        self._call(
            "DELETE",
            f"projects/{project}/apps/{app}/scopes/{name}",
            None,
            organization,
        )

        return self.scopes(project, app, organization)

    def readiness(
        self, project: str, app: str, tag: str, organization: Optional[str] = None
    ) -> list[ReadinessRow]:
        return _as(
            list[ReadinessRow],
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/releases/{tag}/readiness",
                None,
                organization,
            ),
        )

    def check_readiness(
        self,
        project: str,
        app: str,
        tag: str,
        stage: Optional[str] = None,
        organization: Optional[str] = None,
    ) -> ReadinessQueued:
        return _as(
            ReadinessQueued,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/releases/{tag}/readiness",
                {"stage": stage},
                organization,
            ),
        )

    def app_ci(
        self, project: str, app: str, organization: Optional[str] = None
    ) -> CiRuns:
        return _as(
            CiRuns,
            self._call("GET", f"projects/{project}/apps/{app}/ci", None, organization),
        )

    def sync_app_ci(
        self, project: str, app: str, organization: Optional[str] = None
    ) -> CiRuns:
        return _as(
            CiRuns,
            self._call(
                "POST", f"projects/{project}/apps/{app}/ci/sync", None, organization
            ),
        )

    def link_app_ci(
        self,
        project: str,
        app: str,
        ci_host_id: Optional[str],
        job: str,
        organization: Optional[str] = None,
    ) -> CiLink:
        return _as(
            CiLink,
            self._call(
                "PUT",
                f"projects/{project}/apps/{app}/ci",
                {"ci_host_id": ci_host_id, "job": job},
                organization,
            ),
        )

    def run_ci(
        self, project: str, app: str, ref: str, organization: Optional[str] = None
    ) -> CiStarted:
        return _as(
            CiStarted,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/ci/run",
                {"ref": ref},
                organization,
            ),
        )

    def protection(
        self,
        project: str,
        app: str,
        refresh: bool = False,
        organization: Optional[str] = None,
    ) -> Protection:
        return _as(
            Protection,
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/protection",
                None,
                organization,
                refresh="true" if refresh else None,
            ),
        )

    def set_protection(
        self,
        project: str,
        app: str,
        enforce: Optional[bool],
        organization: Optional[str] = None,
    ) -> Protection:
        return _as(
            Protection,
            self._call(
                "PUT",
                f"projects/{project}/apps/{app}/protection",
                {"enforce": enforce},
                organization,
            ),
        )

    def apply_protection(
        self, project: str, app: str, organization: Optional[str] = None
    ) -> Protection:
        return _as(
            Protection,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/protection/apply",
                None,
                organization,
            ),
        )

    def set_app_host(
        self,
        project: str,
        app: str,
        host_id: Optional[str],
        organization: Optional[str] = None,
    ) -> AppHost:
        return _as(
            AppHost,
            self._call(
                "PUT",
                f"projects/{project}/apps/{app}/host",
                {"source_host_id": host_id},
                organization,
            ),
        )

    def hosts(self, organization: Optional[str] = None) -> list[HostRow]:
        return _as(list[HostRow], self._call("GET", "hosts", None, organization))

    def ci_hosts(self, organization: Optional[str] = None) -> list[CiHostRow]:
        return _as(list[CiHostRow], self._call("GET", "ci-hosts", None, organization))

    def add_ci_host(
        self,
        kind: str,
        base_url: str,
        token: str,
        username: str = "",
        name: str = "",
        organization: Optional[str] = None,
    ) -> CiHostRow:
        return _as(
            CiHostRow,
            self._call(
                "POST",
                "ci-hosts",
                {
                    "kind": kind,
                    "base_url": base_url,
                    "token": token,
                    "username": username,
                    "name": name,
                },
                organization,
            ),
        )

    def test_ci_host(self, id: str, organization: Optional[str] = None) -> CiHostTest:
        return _as(
            CiHostTest, self._call("POST", f"ci-hosts/{id}/test", None, organization)
        )

    def import_organizations(
        self, host: str, organization: Optional[str] = None
    ) -> ImportOrganizations:
        return _as(
            ImportOrganizations,
            self._call(
                "GET", "import/github/organizations", None, organization, host=host
            ),
        )

    def import_preview(
        self, host: str, login: str, organization: Optional[str] = None
    ) -> ImportPreview:
        return _as(
            ImportPreview,
            self._call(
                "GET",
                f"import/github/organizations/{login}",
                None,
                organization,
                host=host,
            ),
        )

    def import_organization(
        self, body: dict, organization: Optional[str] = None
    ) -> JobQueued:
        return _as(JobQueued, self._call("POST", "import/github", body, organization))

    def deployments(self, project: str, app: str) -> Deployments:
        return _as(
            Deployments, self._call("GET", f"projects/{project}/apps/{app}/deployments")
        )

    def sync_deployments(self, project: str, app: str) -> Deployments:
        return _as(
            Deployments,
            self._call("POST", f"projects/{project}/apps/{app}/deployments/sync"),
        )

    def record_deployment(
        self,
        project: str,
        app: str,
        target: str,
        version: str,
        stage: Optional[str] = None,
        url: Optional[str] = None,
        sha: Optional[str] = None,
        ok: bool = True,
    ) -> DeploymentRow:
        return _as(
            DeploymentRow,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/deployments",
                {
                    "target": target,
                    "version": version,
                    "stage": stage,
                    "url": url,
                    "sha": sha,
                    "ok": ok,
                },
            ),
        )

    def matrix(self) -> Matrix:
        return _as(Matrix, self._call("GET", "matrix"))

    def version(self) -> Version:
        return _as(Version, self._call("GET", "version"))

    def whoami(self) -> Me:
        return _as(
            Me,
            _request(
                "GET", f"{self.server}/api/v1/me", token=self.token, client=self.client
            )
            or {},
        )

    def organizations(self) -> list[OrganizationRow]:
        return _as(list[OrganizationRow], self._call("GET", "organizations"))

    def projects(self, organization: Optional[str] = None) -> list[ProjectRow]:
        return _as(list[ProjectRow], self._call("GET", "projects", None, organization))

    def teams(self, organization: Optional[str] = None) -> list[TeamRow]:
        return _as(list[TeamRow], self._call("GET", "teams", None, organization))

    def members(self, organization: Optional[str] = None) -> list[MemberRow]:
        return _as(list[MemberRow], self._call("GET", "members", None, organization))

    def create_project(
        self, name: str, description: str = "", organization: Optional[str] = None
    ) -> Created:
        return _as(
            Created,
            self._call(
                "POST",
                "projects",
                {"name": name, "description": description},
                organization,
            ),
        )

    def create_team(
        self, name: str, description: str = "", organization: Optional[str] = None
    ) -> Created:
        return _as(
            Created,
            self._call(
                "POST",
                "teams",
                {"name": name, "description": description},
                organization,
            ),
        )

    def add_team_member(
        self, team_id: str, user_id: str, organization: Optional[str] = None
    ) -> Ok:
        return _as(
            Ok,
            self._call(
                "POST",
                f"teams/{_segment(team_id)}/members",
                {"user_id": user_id},
                organization,
            ),
        )

    def assign_project_team(
        self,
        project_id: str,
        team_id: Optional[str],
        organization: Optional[str] = None,
    ) -> Ok:
        return _as(
            Ok,
            self._call(
                "PUT",
                f"projects/{_segment(project_id)}/team",
                {"team_id": team_id},
                organization,
            ),
        )

    def remove_team_member(
        self, team_id: str, user_id: str, organization: Optional[str] = None
    ) -> None:
        self._call("DELETE", f"teams/{team_id}/members/{user_id}", None, organization)

    def remove_member(self, user_id: str, organization: Optional[str] = None) -> None:
        self._call("DELETE", f"members/{user_id}", None, organization)

    def invitations(self, organization: Optional[str] = None) -> list[InvitationRow]:
        return _as(
            list[InvitationRow], self._call("GET", "invitations", None, organization)
        )

    def invite(
        self, email: str, role: str, organization: Optional[str] = None
    ) -> InvitationRow:
        return _as(
            InvitationRow,
            self._call(
                "POST", "invitations", {"email": email, "role": role}, organization
            ),
        )

    def cancel_invitation(self, id: str, organization: Optional[str] = None) -> None:
        self._call("DELETE", f"invitations/{id}", None, organization)

    def plugin_options(
        self, slug: str, organization: Optional[str] = None
    ) -> PluginOptions:
        return _as(
            PluginOptions,
            self._call("GET", f"plugins/{slug}/options", None, organization),
        )

    def set_plugin_options(
        self, slug: str, options: dict[str, Any], organization: Optional[str] = None
    ) -> PluginOptions:
        """Replaces the plugin's options: a key left out is deleted, except a secret, which an empty value keeps and `None` deletes."""
        return _as(
            PluginOptions,
            self._call(
                "PUT", f"plugins/{slug}/options", {"options": options}, organization
            ),
        )

    def identity_token(
        self,
        audience: str,
        project_id: Optional[str] = None,
        app_id: Optional[str] = None,
    ) -> dict:
        """A short-lived OIDC token the platform signs about this organization for `audience` — what a deploy target hands to a cloud instead of a stored key."""
        return self._call(
            "POST",
            "identity/token",
            {"audience": audience, "project_id": project_id, "app_id": app_id},
        )

    def set_member_role(
        self, user_id: str, role: str, organization: Optional[str] = None
    ) -> Ok:
        return _as(
            Ok,
            self._call(
                "PATCH", f"members/{_segment(user_id)}", {"role": role}, organization
            ),
        )

    def access_audit(
        self, service: Optional[str] = None, organization: Optional[str] = None
    ) -> Audit:
        return _as(
            Audit,
            self._call("GET", "access/audit", None, organization, service=service),
        )

    def access_who(
        self,
        person: Optional[str] = None,
        service: Optional[str] = None,
        organization: Optional[str] = None,
    ) -> Who:
        return _as(
            Who,
            self._call(
                "GET",
                "access/grants",
                None,
                organization,
                person=person,
                service=service,
            ),
        )

    def access_sync(
        self,
        service: Optional[str] = None,
        apply: bool = False,
        reimport: bool = False,
        links: Optional[dict[str, dict[str, str]]] = None,
        organization: Optional[str] = None,
    ) -> Plan:
        body = {
            "service": service,
            "apply": apply,
            "reimport": reimport,
            "links": links,
        }

        return _as(Plan, self._call("POST", "access/syncs", body, organization))

    def access_grant(
        self,
        person: str,
        service: str,
        resource: str,
        level: str,
        account: Optional[str] = None,
        apply: bool = False,
        organization: Optional[str] = None,
    ) -> Plan:
        body = {
            "service": service,
            "resource": resource,
            "level": level,
            "account": account,
            "apply": apply,
        }

        return _as(
            Plan,
            self._call(
                "POST", f"access/people/{_segment(person)}/grants", body, organization
            ),
        )

    def access_revoke(
        self,
        person: str,
        service: str,
        resource: str,
        apply: bool = False,
        organization: Optional[str] = None,
    ) -> Plan:
        path = (
            f"access/people/{_segment(person)}/grants/{_segment(service)}/"
            f"{urllib.parse.quote(resource, safe='/')}"
        )

        return _as(
            Plan,
            self._call("DELETE", path, None, organization, apply=_flag(apply)),
        )

    def access_offboard(
        self,
        person: str,
        apply: bool = False,
        remove_from_platform: bool = False,
        organization: Optional[str] = None,
    ) -> Plan:
        return _as(
            Plan,
            self._call(
                "DELETE",
                f"access/people/{_segment(person)}",
                None,
                organization,
                apply=_flag(apply),
                remove_from_platform=_flag(remove_from_platform),
            ),
        )

    def github_branch_protection(
        self, repo: Optional[str] = None, organization: Optional[str] = None
    ) -> BranchProtection:
        return _as(
            BranchProtection,
            self._call(
                "GET", "access/github/branch-protection", None, organization, repo=repo
            ),
        )

    def github_repo_settings(
        self, repo: Optional[str] = None, organization: Optional[str] = None
    ) -> OrgSettings:
        return _as(
            OrgSettings,
            self._call(
                "GET", "access/github/repo-settings", None, organization, repo=repo
            ),
        )


SCOPES = ("read", "write", "release", "admin")
DEFAULT_SCOPE = "read,write,release,admin"


def parse_scope(value: str) -> list[str]:
    """`read,write` / `read write` → ordered, deduplicated, validated; `read` is always included."""
    wanted = {part for part in value.replace(",", " ").split() if part}
    unknown = sorted(wanted - set(SCOPES))

    if unknown:
        raise ActionPlatformError(
            f"unknown scope: {', '.join(unknown)} (choose from {', '.join(SCOPES)})"
        )

    wanted.add("read")

    return [s for s in SCOPES if s in wanted]


def login(
    server: str,
    open_browser: bool = True,
    echo=print,
    scope: str = DEFAULT_SCOPE,
    name: str | None = None,
) -> Credentials:
    """OAuth device flow against the web app: show a code, open the browser, poll for approval, then swap the session for a scoped bearer token."""
    server = server.rstrip("/")
    scopes = parse_scope(scope)
    start = _request(
        "POST",
        f"{server}/api/auth/device/code",
        {"client_id": CLIENT_ID, "scope": " ".join(scopes)},
    )

    user_code = start["user_code"]
    device_code = start["device_code"]
    interval = int(start.get("interval", 5))
    expires = time.monotonic() + int(start.get("expires_in", 600))
    verify = (
        start.get("verification_uri_complete")
        or start.get("verification_uri")
        or f"{server}/device"
    )

    if not verify.startswith("http"):
        verify = f"{server}{verify}"

    echo(f"Open {verify}")
    echo(f"and confirm the code: {user_code}")

    if open_browser:
        webbrowser.open(verify)

    failures = 0

    while time.monotonic() < expires:
        time.sleep(interval)

        try:
            token = _request(
                "POST",
                f"{server}/api/auth/device/token",
                {
                    "grant_type": DEVICE_GRANT,
                    "device_code": device_code,
                    "client_id": CLIENT_ID,
                },
            )
        except RemoteError as e:
            if e.code == "authorization_pending":
                continue
            if e.code == "slow_down":
                interval += 5
                continue
            if e.code == "access_denied":
                raise ActionPlatformError("login denied in the browser") from e
            if e.code == "expired_token":
                raise ActionPlatformError(
                    "the code expired before it was confirmed — run login again"
                ) from e
            raise
        except ActionPlatformError as e:
            failures += 1

            if failures > MAX_POLL_FAILURES:
                raise ActionPlatformError(
                    f"cannot reach {server} — giving up after {failures} attempts: {e}"
                ) from e

            echo(f"({e}; retrying)")
            continue

        failures = 0

        access = token.get("access_token")

        if not access:
            raise ActionPlatformError(f"unexpected token response: {token}")

        granted = (token.get("scope") or " ".join(scopes)).replace(",", " ")
        minted = _request(
            "POST",
            f"{server}/api/auth/tokens",
            {"scope": granted, "name": name or _device_name()},
            token=access,
        )
        scope = minted.get("scope")
        creds = Credentials(
            server=server,
            token=minted["token"],
            scope=(" ".join(scope) if isinstance(scope, list) else scope) or granted,
        )
        save(creds)

        return creds

    raise ActionPlatformError("login timed out — run it again")


def login_with_token(server: str, token: str) -> tuple[Credentials, Me]:
    """Keep a bearer token minted elsewhere (the web app, `action-platform-api tokens issue`) once the platform accepts it."""
    server = server.rstrip("/")
    token = token.strip()

    if len(token.split(".")) != 3:
        raise ActionPlatformError(
            "that is not an API token: copy the whole token the web app or "
            "`action-platform-api tokens issue` printed"
        )

    try:
        who = _as(
            Me, _request("GET", f"{server}/api/v1/me", token=token, client=CLIENT_ID)
        )
    except RemoteError as e:
        if e.status == 401:
            raise ActionPlatformError(
                f"{server} refused the token: it is invalid, expired or revoked"
            ) from e
        raise

    creds = Credentials(server=server, token=token, scope=" ".join(who.scope or []))
    save(creds)

    return creds, who


def _device_name() -> str:
    try:
        return f"{getpass.getuser()}@{socket.gethostname()}"
    except Exception:
        return "cli"
