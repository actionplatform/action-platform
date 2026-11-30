from fastapi import APIRouter, Depends, Request

from app.api.dependencies import (
    AppsDep,
    DbDep,
    SnapshotDep,
    brief_answer,
    legacy_surface,
)
from app.schemas.apps import (
    AppDetail,
    AppEntry,
    AppRow,
    Branch,
    Commit,
    GitflowReport,
    Release,
)
from app.schemas.briefs import BriefView
from app.schemas.projects import (
    AddAppRequest,
    InitRequest,
    InitResult,
    SyncRequest,
)
from app.services.workspace.gitflow_prompt import GitflowPrompt

router = APIRouter(
    prefix="/api/apps",
    tags=["apps"],
    deprecated=True,
    dependencies=[Depends(legacy_surface)],
)


@router.get("")
def list_apps(
    request: Request,
    apps: AppsDep,
) -> list[AppRow]:
    """Every app, or only those within the caller's reach when the gate said which."""
    return [
        AppRow.model_validate(row)
        for row in apps.list(only=getattr(request.state, "allowed_registry_ids", None))
    ]


@router.post("", status_code=201)
def add_app(
    body: AddAppRequest,
    apps: AppsDep,
) -> AppEntry:
    return AppEntry.model_validate(
        apps.add(body.url, body.name, body.credentials, body.install)
    )


@router.post("/init", status_code=201)
def init_app(
    body: InitRequest,
    apps: AppsDep,
) -> InitResult:
    return InitResult.model_validate(apps.init(body))


@router.get("/{id}")
def app_detail(
    id: str,
    snapshot: SnapshotDep,
) -> AppDetail:
    return AppDetail.model_validate(snapshot.detail(id))


@router.delete("/{id}", status_code=204)
def remove_app(
    id: str,
    apps: AppsDep,
) -> None:
    apps.remove(id)


@router.post("/{id}/sync")
def sync_app(
    id: str,
    apps: AppsDep,
    body: SyncRequest | None = None,
) -> AppEntry:
    return AppEntry.model_validate(
        apps.sync(
            id, body.credentials if body else None, reset=bool(body and body.reset)
        )
    )


@router.get("/{id}/gitflow")
def app_gitflow(
    id: str,
    snapshot: SnapshotDep,
) -> GitflowReport:
    return GitflowReport.model_validate(snapshot.gitflow(id))


@router.get(
    "/{id}/gitflow/prompt",
    response_model=BriefView,
    responses={200: {"content": {"text/markdown": {}}}},
)
def app_gitflow_prompt(
    id: str,
    request: Request,
    snapshot: SnapshotDep,
    db: DbDep,
):
    """A self-contained Markdown brief a coding agent follows to make the branch pass the git-flow audit: text/markdown, or `{markdown}` when the caller accepts JSON."""
    markdown = GitflowPrompt(db, snapshot).build(id)

    return brief_answer(request, markdown, BriefView)


@router.get("/{id}/commits")
def app_commits(
    id: str,
    snapshot: SnapshotDep,
    limit: int = 20,
) -> list[Commit]:
    return [Commit.model_validate(row) for row in snapshot.commits(id, limit)]


@router.get("/{id}/tags")
def app_tags(
    id: str,
    snapshot: SnapshotDep,
) -> list[str]:
    return snapshot.tags(id)


@router.get("/{id}/releases")
def app_releases(
    id: str,
    snapshot: SnapshotDep,
) -> list[Release]:
    return [Release.model_validate(row) for row in snapshot.releases(id)]


@router.get("/{id}/branches")
def app_branches(
    id: str,
    snapshot: SnapshotDep,
) -> list[Branch]:
    return [Branch.model_validate(row) for row in snapshot.branches(id)]
