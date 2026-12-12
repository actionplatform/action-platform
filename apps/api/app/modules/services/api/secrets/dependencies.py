"""The secrets services a route declares: each opens backends with the platform's OIDC identity for the caller's organization, or for the runtime token's."""

from typing import Annotated

from fastapi import Depends, Request

from app.api.dependencies import OrgDep
from app.api.dependencies.services import get_db
from app.modules.services.services.secrets import (
    BackendFactory,
    ConnectionsService,
    RuntimeTokens,
    SecretPolicies,
    SecretsCatalog,
)
from app.schemas.refs import OrganizationRef
from app.services.deployments.identity import AppIdentity
from app.shared.db import DbSession


def factory_for(request: Request, org: OrganizationRef) -> BackendFactory:
    state = request.app.state

    return BackendFactory(
        lambda _: AppIdentity(
            state.db, state.sealer, state.public_url
        ).for_organization(org)
    )


def get_factory(request: Request, org: OrgDep) -> BackendFactory:
    return factory_for(request, org)


def get_connections(
    db: DbSession = Depends(get_db), factory: BackendFactory = Depends(get_factory)
) -> ConnectionsService:
    return ConnectionsService(db, factory)


def get_catalog(
    db: DbSession = Depends(get_db), factory: BackendFactory = Depends(get_factory)
) -> SecretsCatalog:
    return SecretsCatalog(db, factory)


def get_runtime_tokens(db: DbSession = Depends(get_db)) -> RuntimeTokens:
    return RuntimeTokens(db)


def get_policies(db: DbSession = Depends(get_db)) -> SecretPolicies:
    return SecretPolicies(db)


FactoryDep = Annotated[BackendFactory, Depends(get_factory)]
ConnectionsDep = Annotated[ConnectionsService, Depends(get_connections)]
CatalogDep = Annotated[SecretsCatalog, Depends(get_catalog)]
RuntimeTokensDep = Annotated[RuntimeTokens, Depends(get_runtime_tokens)]
PoliciesDep = Annotated[SecretPolicies, Depends(get_policies)]
