import hmac
import logging
import os
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from action_platform.bootstrap import bootstrap
from action_platform.core.exception import ActionPlatformError, ConfigError
from action_platform.core.rest import PermissionMissing
from action_platform.core.security.destination import NetworkPolicy, guard_networks
from action_platform.plugins import registry
from action_platform.runtime.settings import settings
from app import api_version
from app.api import openapi
from app.api.gate import AccessGate
from app.api.ratelimit import use_counters
from app.api.routes import router as routes
from app.core.auth.crypto import Sealer
from app.core.auth.secrets import Secrets
from app.core.db import Database
from app.core.db.counters import DatabaseCounters
from app.core.errors import ServiceError
from app.core.shared.mail import Mailer, mailer_from_env
from app.modules.events import watch_changes
from app.services.auth.errors import AuthError
from app.services.auth.google import GoogleConfig
from app.services.auth.service import AuthService
from app.services.integrations.hosts import AppHostCredentials
from app.services.integrations.hosts.github_permissions import explain_for
from app.services.integrations.plugins import organization_options, reseal
from app.services.security import watch_deployments
from app.services.wiring import forget_registry, repository_of, start_registry
from app.services.workspace.git_auth import use_resolver

log = logging.getLogger("action_platform.api")

OPEN_PATHS = {
    "/api/version",
    "/api/health",
    "/docs",
    "/openapi.json",
    "/redoc",
    "/.well-known/openid-configuration",
    "/.well-known/jwks.json",
}
SELF_AUTHENTICATED = ("/api/v1/", "/api/auth/")
CALLER_ONLY = "/api/apps"


def build(
    cors_origins: list[str] | None = None,
    token: str | None = None,
    database_url: str | None = None,
    auth_secret: str | None = None,
    public_url: str | None = None,
    mailer: Mailer | None = None,
    google: GoogleConfig | None = None,
) -> FastAPI:
    app = openapi.PlatformAPI(title="action-platform", version=api_version())
    forget_registry()
    app.state.db = None
    url = settings.database.url if database_url is None else database_url

    if not url:
        raise ConfigError(
            "AP_DATABASE_URL is empty: the API keeps accounts, apps and jobs in a database."
        )

    app.state.db = Database(url, settings.database)
    watch_changes()

    if settings.database.auto_migrate:
        app.state.db.migrate()
    elif app.state.db.behind():
        log.warning(
            "database behind head: run `action-platform-api db migrate` — /api/version reports ready=false until then"
        )
    use_counters(DatabaseCounters(app.state.db))
    start_registry(app.state.db)
    watch_deployments(app.state.db)

    secret = settings.api.auth_secret if auth_secret is None else auth_secret
    app.state.secrets = Secrets(secret) if secret else None
    app.state.sealer = Sealer(app.state.secrets) if app.state.secrets else None
    use_resolver(AppHostCredentials(app.state.db, app.state.sealer))
    registry.use_options(organization_options(app.state.db, app.state.sealer))

    if not app.state.db.behind() and (
        resealed := reseal(app.state.db, app.state.sealer)
    ):
        log.info("sealed %d plugin secrets stored in plain text", resealed)

    if app.state.secrets and not app.state.db.behind():
        with app.state.db.session() as db:
            unclaimed = AuthService(db, app.state.secrets).user_count() == 0

        if unclaimed:
            log.warning(
                "no account yet: the first sign-up needs the setup token, printed by `action-platform-api setup token`"
            )
    base = (settings.api.public_url if public_url is None else public_url).rstrip("/")
    app.state.verification_uri = f"{base}/device"
    app.state.public_url = base
    app.state.mailer = mailer_from_env(os.environ) if mailer is None else mailer
    google = GoogleConfig.from_env(os.environ) if google is None else google
    app.state.google = google if google.configured else None
    expected = settings.api.token if token is None else token

    if not expected and not settings.api.allow_unauthenticated:
        raise ConfigError(
            "AP_API_TOKEN is empty: every route would be open. Set the shared secret "
            "(the web app sends it as Authorization: Bearer) or, for local development "
            "only, AP_ALLOW_UNAUTHENTICATED=1."
        )

    if expected:

        @app.middleware("http")
        async def _require_token(request: Request, call_next):
            path = request.url.path

            if (
                path in OPEN_PATHS
                or path.startswith(SELF_AUTHENTICATED)
                or request.method == "OPTIONS"
                or getattr(request.state, "caller", None) is not None
            ):
                return await call_next(request)

            if path == CALLER_ONLY or path.startswith(CALLER_ONLY + "/"):
                return JSONResponse(
                    status_code=401,
                    content={
                        "detail": "this route needs a signed-in caller: call it under /api/v1/projects/{project}/apps/{app}"
                    },
                )

            header = request.headers.get("authorization", "")
            given = header[7:] if header.lower().startswith("bearer ") else ""

            if not hmac.compare_digest(given, expected):
                return JSONResponse(
                    status_code=401,
                    content={"detail": "missing or invalid API token"},
                )

            return await call_next(request)

    if cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=[
                "authorization",
                "content-type",
                "x-organization",
                "x-session-token",
                "x-session-cookie",
                "x-action-platform-client",
            ],
        )

    @app.exception_handler(AuthError)
    def _auth_error(_, exc: AuthError):
        return JSONResponse(
            status_code=exc.status,
            content={
                "detail": exc.detail,
                "error": exc.code,
                "error_description": exc.detail,
            },
        )

    @app.exception_handler(ServiceError)
    def _service_error(_, exc: ServiceError):
        detail = (
            {
                "code": exc.code,
                "detail": str(exc),
                **({"next_step": exc.next_step} if exc.next_step else {}),
                **({"reason": str(exc), "hint": exc.hint} if exc.hint else {}),
                **({"retryable": exc.retryable} if exc.retryable is not None else {}),
            }
            if exc.code
            else str(exc)
        )

        return JSONResponse(status_code=exc.status, content={"detail": detail})

    @app.exception_handler(PermissionMissing)
    def _permission_missing(request: Request, exc: PermissionMissing):
        state = request.app.state
        caller = getattr(request.state, "caller", None)
        organization = getattr(caller, "organization", None)

        return JSONResponse(
            status_code=400,
            content={
                "detail": explain_for(
                    state.db,
                    state.sealer,
                    exc,
                    organization.id if organization is not None else None,
                )
            },
        )

    @app.exception_handler(ActionPlatformError)
    def _platform_error(_, exc: ActionPlatformError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    app.include_router(routes)

    app.add_middleware(AccessGate, state=app.state, repo_of=repository_of)

    return app


def create_app() -> FastAPI:
    """The factory a uvicorn worker or reloader imports in a process of its own, which starts like any entry point."""
    bootstrap("api", version=api_version())
    guard_networks(NetworkPolicy.from_env(os.environ))
    origins = [o for o in os.environ.get("AP_CORS", "").split(",") if o]

    return build(origins or None)


def serve(
    host: str,
    port: int,
    cors_origins: list[str] | None = None,
    reload: bool = False,
    workers: int = 1,
) -> None:
    """One uvicorn process by default; `workers` > 1 forks that many, each with its own pool — the clone cache is per process, so a request may fetch what another process already has."""
    if reload:
        os.environ["AP_CORS"] = ",".join(cors_origins or [])
        uvicorn.run(
            "app.api.app:create_app",
            factory=True,
            host=host,
            port=port,
            reload=True,
            reload_dirs=[str(Path(__file__).resolve().parents[1])],
            log_level="info",
        )
        return

    if workers > 1:
        os.environ["AP_CORS"] = ",".join(cors_origins or [])
        uvicorn.run(
            "app.api.app:create_app",
            factory=True,
            host=host,
            port=port,
            workers=workers,
            log_level="warning",
            proxy_headers=True,
            forwarded_allow_ips=settings.api.forwarded_allow_ips,
        )
        return

    uvicorn.run(
        build(cors_origins),
        host=host,
        port=port,
        log_level="warning",
        proxy_headers=True,
        forwarded_allow_ips=settings.api.forwarded_allow_ips,
    )
