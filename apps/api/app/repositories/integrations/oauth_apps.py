"""The OAuth apps and GitHub App each organization connects its code hosts and services with."""

from __future__ import annotations

import secrets

from sqlalchemy import or_, select

from app.core.db.models import OAuthApp as OAuthAppRow
from app.core.shared.clock import now
from app.core.shared.credentials import AppKey, OAuthApp
from app.repositories.base import (
    PROVIDERS,
    DirectoryBase,
    DirectoryError,
)


class OAuthAppsReads(DirectoryBase):
    def _oauth_row(self, organization_id: str, provider: str) -> OAuthAppRow | None:
        return self.db.get(OAuthAppRow, (organization_id, provider))

    def oauth_app(self, organization_id: str, provider: str) -> OAuthApp | None:
        """The organization's app for `provider`, else the one the deployment sets in the environment (`GITHUB_CLIENT_ID`…)."""
        row = self._oauth_row(organization_id, provider)

        if row is not None and self.sealer is not None:
            return OAuthApp(
                row.client_id,
                self.sealer.open(row.client_secret_encrypted),
                row.base_url,
                row.slug,
                row.owner_avatar_url,
                row.html_url,
            )

        return OAuthApp.from_env(provider)

    def app_key(self, organization_id: str, provider: str) -> AppKey | None:
        row = self._oauth_row(organization_id, provider)

        if (
            row is None
            or self.sealer is None
            or not row.app_id
            or not row.private_key_encrypted
        ):
            return None

        return AppKey(row.app_id, self.sealer.open(row.private_key_encrypted), row.slug)

    def installations_version(self, organization_id: str, provider: str) -> int:
        row = self._oauth_row(organization_id, provider)

        return row.installations_version if row is not None else 0

    def app_webhook_secret(self, organization_id: str, provider: str) -> str | None:
        row = self._oauth_row(organization_id, provider)

        if row is None or self.sealer is None or not row.webhook_secret_encrypted:
            return None

        return self.sealer.open(row.webhook_secret_encrypted)

    def app_webhook_secrets(self, provider: str, app_id: str | None) -> dict[str, str]:
        """organization id → the webhook secret it keeps for the app `app_id` of `provider`, or for an app saved without its id, for routing a delivery to the organizations that hold it."""
        if self.sealer is None:
            return {}

        rows = self.db.scalars(
            select(OAuthAppRow).where(
                OAuthAppRow.provider == provider,
                or_(OAuthAppRow.app_id == app_id, OAuthAppRow.app_id.is_(None)),
                OAuthAppRow.webhook_secret_encrypted.is_not(None),
            )
        )

        return {
            row.organization_id: self.sealer.open(row.webhook_secret_encrypted)
            for row in rows
            if row.webhook_secret_encrypted
        }

    def shares_app(self, organization_id: str, provider: str) -> bool:
        """Whether another organization keeps the same app (same app id) as this one."""
        row = self._oauth_row(organization_id, provider)

        if row is None or not row.app_id:
            return False

        return (
            self.db.scalar(
                select(OAuthAppRow.organization_id).where(
                    OAuthAppRow.provider == provider,
                    OAuthAppRow.app_id == row.app_id,
                    OAuthAppRow.organization_id != organization_id,
                )
            )
            is not None
        )

    def oauth_apps(self, organization_id: str) -> dict[str, OAuthApp | None]:
        return {
            provider: self.oauth_app(organization_id, provider)
            for provider in PROVIDERS
        }


class OAuthAppsWrites(OAuthAppsReads):
    def save_oauth_app(
        self,
        organization_id: str,
        provider: str,
        client_id: str,
        client_secret: str,
        base_url: str | None,
        slug: str | None = None,
        app_id: str | None = None,
        private_key: str | None = None,
        webhook_secret: str | None = None,
        owner_avatar_url: str | None = None,
        html_url: str | None = None,
    ) -> OAuthApp:
        if provider not in PROVIDERS:
            raise DirectoryError("unknown provider")

        if self.sealer is None:
            raise DirectoryError("auth secret is not configured")

        client_id = client_id.strip()
        client_secret = client_secret.strip()

        if not client_id or not client_secret:
            raise DirectoryError("client id and secret are required")

        row = self._oauth_row(organization_id, provider) or OAuthAppRow(
            organization_id=organization_id, provider=provider
        )
        row.client_secret_encrypted = self.sealer.seal(client_secret)
        row.base_url = (base_url or "").strip() or None
        same_app = row.client_id == client_id
        row.client_id = client_id
        row.slug = slug or (row.slug if same_app else None)
        row.app_id = app_id or (row.app_id if same_app else None)
        row.private_key_encrypted = (
            self.sealer.seal(private_key)
            if private_key
            else (row.private_key_encrypted if same_app else None)
        )
        row.webhook_secret_encrypted = (
            self.sealer.seal(webhook_secret)
            if webhook_secret
            else (row.webhook_secret_encrypted if same_app else None)
        )
        row.owner_avatar_url = owner_avatar_url or (
            row.owner_avatar_url if same_app else None
        )
        row.html_url = html_url or (row.html_url if same_app else None)
        row.updated_at = now()
        self.db.add(row)
        self.db.flush()

        return OAuthApp(
            client_id,
            client_secret,
            row.base_url,
            row.slug,
            row.owner_avatar_url,
            row.html_url,
        )

    def bump_installations_version(
        self, organization_ids: frozenset[str], provider: str
    ) -> None:
        rows = self.db.scalars(
            select(OAuthAppRow).where(
                OAuthAppRow.provider == provider,
                OAuthAppRow.organization_id.in_(organization_ids),
            )
        )

        for row in rows:
            row.installations_version = (row.installations_version or 0) + 1

        self.db.flush()

    def rotate_app_webhook_secret(self, organization_id: str, provider: str) -> str:
        if self.sealer is None:
            raise DirectoryError("auth secret is not configured")

        row = self._oauth_row(organization_id, provider)

        if row is None:
            raise DirectoryError(f"no {provider} app is configured")

        secret = secrets.token_urlsafe(32)
        row.webhook_secret_encrypted = self.sealer.seal(secret)
        row.updated_at = now()
        self.db.flush()

        return secret

    def clear_oauth_app(self, organization_id: str, provider: str) -> None:
        row = self._oauth_row(organization_id, provider)

        if row is not None:
            self.db.delete(row)
            self.db.flush()
