"""The token a deploy target asks for while a job runs: signed by the platform about the app the job is for."""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy import select

from app.core.auth.crypto import Sealer
from app.core.db.database import Database
from app.core.db.models import App, Organization, Project
from app.services.identity.issuer import IdentityIssuer, subject_for

CHECK_PROJECT = "connection"
CHECK_APP = "check"


class AppIdentity:
    def __init__(
        self, database: Database, sealer: Sealer | None, issuer_url: str
    ) -> None:
        self.database = database
        self.sealer = sealer
        self.issuer_url = issuer_url

    def minter(
        self,
        organization: Organization | None,
        app: App | None,
        stage: str | None = None,
    ) -> Callable[[str], str] | None:
        """What `ctx.identity_token(audience)` calls — None when the platform cannot sign."""
        if organization is None or app is None or self.sealer is None:
            return None

        with self.database.session() as db:
            project = db.get(Project, app.project_id)

        project_slug = project.slug if project else None
        subject = subject_for(organization.slug, project_slug, app.name)
        issuer = IdentityIssuer(self.database, self.sealer, self.issuer_url)

        def mint(audience: str) -> str:
            return issuer.mint(
                subject,
                audience,
                organization=organization.slug,
                project=project_slug,
                app=app.name,
                stage=stage,
            )

        return mint

    def of_registry(
        self, registry_id: str, stage: str | None = None
    ) -> Callable[[str], str] | None:
        """The minter for the app the platform keeps under `registry_id`; None when it does not know the app."""
        with self.database.session() as db:
            app = db.scalar(select(App).where(App.registry_id == registry_id))
            project = db.get(Project, app.project_id) if app else None
            organization = (
                db.get(Organization, project.organization_id) if project else None
            )

        return self.minter(organization, app, stage)

    def for_organization(
        self, organization: Organization
    ) -> Callable[[str], str] | None:
        """The token a deploy of the organization's first app would carry; an organization without apps gets the one of a stand-in app, which every trust policy written for the organization still matches."""
        if self.sealer is None:
            return None

        with self.database.session() as db:
            found = db.execute(
                select(Project.slug, App.name)
                .join(App, App.project_id == Project.id)
                .where(Project.organization_id == organization.id)
                .order_by(Project.slug, App.name)
            ).first()

        project_slug, app_name = found if found else (CHECK_PROJECT, CHECK_APP)
        subject = subject_for(organization.slug, project_slug, app_name)
        issuer = IdentityIssuer(self.database, self.sealer, self.issuer_url)

        def mint(audience: str) -> str:
            return issuer.mint(
                subject,
                audience,
                organization=organization.slug,
                project=project_slug,
                app=app_name,
            )

        return mint
