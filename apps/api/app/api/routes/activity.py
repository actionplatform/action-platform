from fastapi import APIRouter, Depends

from app.api.dependencies import (
    FlowDep,
    legacy_surface,
)
from app.schemas import activity as schemas

router = APIRouter(
    prefix="/api/apps",
    tags=["flow"],
    deprecated=True,
    dependencies=[Depends(legacy_surface)],
)


@router.post("/{id}/branches", status_code=201)
def start_branch(
    id: str,
    body: schemas.StartBranchRequest,
    flow: FlowDep,
) -> schemas.BranchResult:
    return schemas.BranchResult.model_validate(flow.start_branch(id, body))


@router.get("/{id}/branches/plan")
def plan_branch(
    id: str,
    kind: str,
    flow: FlowDep,
    code: str = "",
    slug: str | None = None,
) -> schemas.BranchResult:
    return schemas.BranchResult.model_validate(flow.plan_branch(id, kind, code, slug))


@router.post("/{id}/checkout")
def checkout(
    id: str,
    body: schemas.CheckoutRequest,
    flow: FlowDep,
) -> schemas.CheckedOut:
    return schemas.CheckedOut(**flow.checkout(id, body.branch))


@router.get("/{id}/pull-request")
def propose_pull_request(
    id: str,
    flow: FlowDep,
    base: str | None = None,
    title: str | None = None,
) -> schemas.PullRequestProposal:
    return schemas.PullRequestProposal.model_validate(flow.propose_pr(id, base, title))


@router.post("/{id}/pull-request", status_code=201)
def open_pull_request(
    id: str,
    body: schemas.PullRequestRequest,
    flow: FlowDep,
) -> schemas.PullRequestResult:
    return schemas.PullRequestResult.model_validate(flow.open_pr(id, body))


@router.post("/{id}/merge")
def merge_pull_request(
    id: str,
    body: schemas.MergeRequest,
    flow: FlowDep,
) -> schemas.MergeResult:
    return schemas.MergeResult.model_validate(flow.merge_pr(id, body))


@router.post("/{id}/issues", status_code=201)
def create_issue(
    id: str,
    body: schemas.NewIssueRequest,
    flow: FlowDep,
) -> schemas.NewIssueResult:
    return schemas.NewIssueResult.model_validate(flow.create_issue(id, body))


@router.post("/{id}/push", status_code=201)
def push_branch(
    id: str,
    body: schemas.PushBranchRequest,
    flow: FlowDep,
) -> schemas.BranchPushed:
    return schemas.BranchPushed.model_validate(flow.push(id, body))
