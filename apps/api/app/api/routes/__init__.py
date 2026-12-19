"""Every route the API serves — one file per context, mirroring the menu; routers are mounted in this order."""

from fastapi import APIRouter

from app.api.routes import (
    activity,
    ai,
    apps,
    configuration,
    deployments,
    feedback,
    identity,
    insights,
    instance,
    jobs,
    protection,
    releases,
    security,
    service_access,
    templates,
)
from app.api.routes.auth import (
    device,
    google,
    invitations as invites,
    password,
    sessions,
    setup,
)
from app.api.routes.integrations import (
    ci_hosts,
    connections,
    github_app,
    hosts,
    oauth_apps,
    oauth_flow,
    plugin_checks,
    plugins,
    template_sources,
    webhooks,
)
from app.api.routes.organization import (
    audit as org_audit,
    identity as org_identity,
    invitations,
    members,
    sessions as connected_apps,
    settings,
)
from app.api.routes.projects import (
    adoption as project_adoption,
    ai_fix as project_ai_fix,
    app_view as project_app_view,
    apps as project_apps,
    back_merge as project_back_merge,
    branches as project_branches,
    change_runs as project_change_runs,
    ci as project_ci,
    deploy_targets as project_deploy_targets,
    deployments as project_deployments,
    observe as project_observe,
    organization_import,
    projects,
    readiness as project_readiness,
    release_notes as project_release_notes,
    rollout as project_rollout,
    runtime as project_runtime,
    scopes as project_scopes,
)
from app.modules.agents.api import (
    organization_routes as agent_organization_routes,
    sessions_routes as agent_sessions_routes,
    settings_routes as agent_settings_routes,
)
from app.modules.context.api import entries_routes as context_routes
from app.modules.events.api import stream_routes as event_stream_routes
from app.modules.governance.api import approvals_routes, freezes_routes
from app.modules.hub.api import items_routes as hub_routes
from app.modules.live.api import live_routes, settings_routes as live_settings_routes
from app.modules.services.api import (
    app_services_routes,
    runtime_tokens_routes,
    secret_connections_routes,
    secret_policy_routes,
    secrets_routes,
    secrets_runtime_routes,
)

routers = [
    sessions,
    password,
    google,
    setup,
    invites,
    device,
    connected_apps,
    org_identity,
    members,
    invitations,
    org_audit,
    settings,
    ai,
    template_sources,
    hosts,
    webhooks,
    ci_hosts,
    oauth_apps,
    oauth_flow,
    github_app,
    connections,
    projects,
    project_apps,
    project_app_view,
    project_ci,
    project_deployments,
    project_rollout,
    project_readiness,
    project_release_notes,
    project_scopes,
    project_deploy_targets,
    project_change_runs,
    project_runtime,
    project_observe,
    project_adoption,
    project_ai_fix,
    project_back_merge,
    project_branches,
    context_routes,
    agent_sessions_routes,
    agent_organization_routes,
    agent_settings_routes,
    event_stream_routes,
    live_routes,
    live_settings_routes,
    organization_import,
    apps,
    releases,
    deployments,
    activity,
    configuration,
    templates,
    jobs,
    protection,
    freezes_routes,
    approvals_routes,
    hub_routes,
    app_services_routes,
    runtime_tokens_routes,
    secrets_routes,
    secrets_runtime_routes,
    secret_connections_routes,
    secret_policy_routes,
    security,
    plugins,
    plugin_checks,
    identity,
    insights,
    service_access,
    instance,
    feedback,
]

router = APIRouter()

for part in routers:
    router.include_router(part.router)

__all__ = ["router", "routers"]
