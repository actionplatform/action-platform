"""The OAuth apps and GitHub App each organization connects its code hosts and services with."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta

from sqlalchemy import or_, select

from app.core.db.models import OAuthApp as OAuthAppRow
from app.core.shared.clock import now
from app.core.shared.credentials import AppKey, OAuthApp
from app.repositories.base import (
    PROVIDERS,
    DirectoryBase,
    DirectoryError,
)

WEBHOOK_SECRET_OVERLAP = timedelta(hours=24)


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

    def app_webhook_secrets(
        self, provider: str, app_id: str | None
    ) -> dict[str, list[str]]:
        """organization id → the webhook secrets it accepts for the app `app_id` of `provider`, or for an app saved without its id: the current one, and the one a rotation replaced until the overlap ends."""
        sealer = self.sealer

        if sealer is None:
            return {}

        rows = self.db.scalars(
            select(OAuthAppRow).where(
                OAuthAppRow.provider == provider,
                or_(OAuthAppRow.app_id == app_id, OAuthAppRow.app_id.is_(None)),
                OAuthAppRow.webhook_secret_encrypted.is_not(None),
            )
        )

        since = now() - WEBHOOK_SECRET_OVERLAP
        accepted: dict[str, list[str]] = {}

        for row in rows:
            if not row.webhook_secret_encrypted:
                continue

            kept = [sealer.open(row.webhook_secret_encrypted)]

            if (
                row.previous_webhook_secret_encrypted
                and row.webhook_secret_rotated_at is not None
                and row.webhook_secret_rotated_at > since
            ):
                kept.append(sealer.open(row.previous_webhook_secret_encrypted))

            accepted[row.organization_id] = kept

        return accepted

    def _sharing_rows(self, row: OAuthAppRow) -> list[OAuthAppRow]:
        if not row.app_id:
            return [row]

        return list(
            self.db.scalars(
                select(OAuthAppRow)
                .where(
                    OAuthAppRow.provider == row.provider,
                    OAuthAppRow.app_id == row.app_id,
                )
                .order_by(OAuthAppRow.organization_id)
            )
        )

    def shares_app(self, organization_id: str, provider: str) -> bool:
        """Whether another organization keeps the same app (same app id) as this one."""
        row = self._oauth_row(organization_id, provider)

        if row is None:
            return False

        return len(self._sharing_rows(row)) > 1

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

        if webhook_secret or not same_app:
            row.previous_webhook_secret_encrypted = None
            row.webhook_secret_rotated_at = None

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

    def rotate_app_webhook_secret(
        self, organization_id: str, provider: str
    ) -> tuple[str, list[str], datetime]:
        """A new webhook secret for the organization's app and every organization that keeps the same app, since the code host signs with one secret per app; each keeps accepting the secret it had until the overlap ends. Answers the secret, the organizations it reached and when the replaced secret stops verifying."""
        if self.sealer is None:
            raise DirectoryError("auth secret is not configured")

        row = self._oauth_row(organization_id, provider)

        if row is None:
            raise DirectoryError(f"no {provider} app is configured")

        secret = secrets.token_urlsafe(32)
        at = now()
        reached = []

        for shared in self._sharing_rows(row):
            shared.previous_webhook_secret_encrypted = shared.webhook_secret_encrypted
            shared.webhook_secret_encrypted = self.sealer.seal(secret)
            shared.webhook_secret_rotated_at = at
            shared.updated_at = at
            reached.append(shared.organization_id)

        self.db.flush()

        return secret, reached, at + WEBHOOK_SECRET_OVERLAP

    def clear_oauth_app(self, organization_id: str, provider: str) -> None:
        row = self._oauth_row(organization_id, provider)

        if row is not None:
            self.db.delete(row)
            self.db.flush()
