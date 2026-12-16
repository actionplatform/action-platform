"""The hub: skills, plugins and assets an organization publishes, versions and installs, each visible at the organization, one project or one app. Nothing is public."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Response

from app.api.dependencies import CallerDep, OrgDep, ProjectDirectoryDep
from app.modules.hub.api.dependencies import (
    ADMIN,
    PUBLISH,
    READ,
    CatalogDep,
    HubAccess,
    InstallsDep,
    PublisherDep,
)
from app.modules.hub.schemas import (
    InstallPlan,
    InstallRequest,
    ItemDetail,
    ItemRequest,
    Items,
    ItemView,
    Kind,
    Published,
    VersionUpload,
    VersionView,
    Visibility,
)
from app.modules.hub.services import OfficialPlugins, QualityRejected, Search, Upload

router = APIRouter(prefix="/api/v1/hub", tags=["hub"])

ZIP: dict[int | str, dict[str, Any]] = {
    200: {"content": {"application/zip": {}}, "description": "The package"}
}


def _access(caller: CallerDep, org: OrgDep, writes: ProjectDirectoryDep) -> HubAccess:
    return HubAccess(caller, org, writes)


@router.get("/items")
def search_items(
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    catalog: CatalogDep,
    kind: Kind | None = None,
    q: str | None = None,
    scope: Visibility | None = None,
    target: str | None = None,
) -> Items:
    """The items the caller reaches, matching `kind`, `scope`, the text `q` and a `target` the newest version declares, then the official plugins as read-only items."""
    access = _access(caller, org, writes)
    search = Search(kind, scope, q or None, target or None)
    found = catalog.search(org.id, search)
    items = [ItemView.of(row, latest) for row, latest in found if access.readable(row)]

    return Items(items=items + OfficialPlugins().search(search))


@router.post("/items", status_code=201)
def create_item(
    body: ItemRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    catalog: CatalogDep,
) -> ItemView:
    """An item of the organization (owner or admin), of `project_id` or of its `app_id` (developer and up there); `hub.publish` either way."""
    _access(caller, org, writes).allowed(body.project_id, body.app_id, PUBLISH)

    return ItemView.of(catalog.create(org.id, body, caller.user.id))


@router.get("/items/{item_id}")
def get_item(
    item_id: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    catalog: CatalogDep,
) -> ItemDetail:
    official = OfficialPlugins().item(item_id)

    if official is not None:
        return ItemDetail(**official.model_dump())

    access = _access(caller, org, writes)
    item = access.visible(catalog.item(org.id, item_id))
    versions = catalog.history(item)
    latest = next((v for v in versions if v.yanked_at is None), None)

    return ItemDetail(
        **ItemView.of(item, latest).model_dump(),
        versions=[VersionView.of(v) for v in versions],
        can_yank=access.holds(item, ADMIN),
    )


@router.post("/items/{item_id}/versions", status_code=201)
def publish_version(
    item_id: str,
    body: VersionUpload,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    catalog: CatalogDep,
    publisher: PublisherDep,
) -> Published:
    """Publish a version: at most 1 MiB for a skill or plugin and 5 MiB for an asset, a semver above the last one, safe paths, the manifest of its kind, the quality gate (422 with the report below the organization's minimum) and the organization's quota."""
    item = _access(caller, org, writes).permitted(
        catalog.item(org.id, item_id), PUBLISH
    )
    upload = Upload(
        version=body.version,
        content=body.content,
        changelog=body.changelog,
        targets=list(body.targets),
        sha256=body.sha256,
    )

    try:
        outcome = publisher.publish(item, upload, caller.user.id)
    except QualityRejected as error:
        raise HTTPException(
            422,
            {"code": error.code, "detail": str(error), "report": error.report},
        ) from error

    return Published(
        version=VersionView.of(outcome.version), report=outcome.report.to_dict()
    )


@router.get(
    "/items/{item_id}/versions/{version}/download",
    response_class=Response,
    responses=ZIP,
)
def download_version(
    item_id: str,
    version: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    catalog: CatalogDep,
) -> Response:
    """The version's zip archive; `X-Content-SHA256` is its digest."""
    item = _access(caller, org, writes).visible(catalog.item(org.id, item_id))
    row = catalog.version(item, version)

    return Response(
        catalog.content(row),
        media_type="application/zip",
        headers={
            "X-Content-SHA256": row.blob_sha256,
            "Content-Disposition": f'attachment; filename="{item.slug}-{row.version}.zip"',
        },
    )


@router.post("/items/{item_id}/versions/{version}/yank")
def yank_version(
    item_id: str,
    version: str,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    catalog: CatalogDep,
    publisher: PublisherDep,
) -> VersionView:
    """A yanked version stays downloadable but is no longer installed; `hub.admin` at the item's level."""
    item = _access(caller, org, writes).permitted(catalog.item(org.id, item_id), ADMIN)

    return VersionView.of(publisher.yank(item, version, caller.user.id))


@router.post("/items/{item_id}/install:preview")
def preview_install(
    item_id: str,
    body: InstallRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    catalog: CatalogDep,
    installs: InstallsDep,
) -> InstallPlan:
    """What installing would do, writing nothing."""
    item = _access(caller, org, writes).permitted(catalog.item(org.id, item_id), READ)

    return installs.preview(item, body.target, body.version)


@router.post("/items/{item_id}/install", status_code=201)
def install_item(
    item_id: str,
    body: InstallRequest,
    org: OrgDep,
    caller: CallerDep,
    writes: ProjectDirectoryDep,
    catalog: CatalogDep,
    installs: InstallsDep,
) -> InstallPlan:
    """Record the install of a version that is not yanked for `target`."""
    item = _access(caller, org, writes).permitted(catalog.item(org.id, item_id), READ)

    return installs.install(item, body.target, body.version, caller.user.id)
