"""The token a deploy target asks for while a job runs: signed by the platform about the app the job is for, and the scope it deploys to."""

from __future__ import annotations

from collections.abc import Callable

from action_platform.core.context import ScopedSigner
from action_platform.core.naming import aws_app_prefix
from app.core.auth.crypto import Sealer
from app.core.db.database import Database
from app.core.db.models import App, Organization
from app.repositories.deployments import AwsLegacyPrefixes
from app.repositories.projects import ProjectsRepository
from app.schemas.refs import OrganizationRef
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
        prefix: str | None = None,
    ) -> ScopedSigner | None:
        """What `ctx.identity_token(audience)` calls with the deploy's stage, or `stage` when it has none — None when the platform cannot sign. The prefix is `prefix` when given, else `aws_app_prefix`, `ap-<org>--<app>-`, unless the scope's AWS resources were made under the old one."""
        if organization is None or app is None or self.sealer is None:
            return None

        with self.database.session() as db:
            project = ProjectsRepository(db).project_of(app)
            legacy = AwsLegacyPrefixes(db).of_app(app.id)

        project_slug = project.slug if project else None
        subject = subject_for(organization.slug, project_slug, app.name)
        issuer = IdentityIssuer(self.database, self.sealer, self.issuer_url)
        readable = aws_app_prefix(organization.slug, app.name)

        def prefix_of(scope: str | None) -> str:
            if prefix:
                return prefix

            return legacy.get(scope, readable) if scope else readable

        def sign(audience: str, scope: str | None) -> str:
            scope = scope or stage

            return issuer.mint(
                subject,
                audience,
                prefix=prefix_of(scope),
                organization=organization.slug,
                project=project_slug,
                app=app.name,
                stage=scope,
            )

        return ScopedSigner(sign)

    def of_registry(
        self, registry_id: str, stage: str | None = None, prefix: str | None = None
    ) -> ScopedSigner | None:
        """The signer for the app the platform keeps under `registry_id`; None when it does not know the app."""
        with self.database.session() as db:
            app, _, organization = ProjectsRepository(db).placement(registry_id)

        return self.minter(organization, app, stage, prefix)

    def for_organization(
        self, organization: OrganizationRef
    ) -> Callable[[str], str] | None:
        """The token a deploy of the organization's first app would carry; an organization without apps gets the one of a stand-in app, which every trust policy written for the organization still matches."""
        if self.sealer is None:
            return None

        with self.database.session() as db:
            found = ProjectsRepository(db).first_app_names(organization.id)

        project_slug, app_name = found or (CHECK_PROJECT, CHECK_APP)
        subject = subject_for(organization.slug, project_slug, app_name)
        issuer = IdentityIssuer(self.database, self.sealer, self.issuer_url)

        def mint(audience: str) -> str:
            return issuer.mint(
                subject,
                audience,
                prefix=aws_app_prefix(organization.slug, app_name),
                organization=organization.slug,
                project=project_slug,
                app=app_name,
            )

        return mint
