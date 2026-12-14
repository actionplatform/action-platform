"""The context entries of an app or a project: `app` names the app, None the project's own entries."""

from __future__ import annotations

from typing import Any

from action_platform.remote.resources.base import Resource, _as
from action_platform.remote.schemas import (
    ContextEntries,
    ContextEntry,
    ContextProposals,
)


class ContextAPI(Resource):
    def _entries(
        self,
        method: str,
        project: str,
        app: str | None,
        body: dict | None,
        organization: str | None,
        **query: Any,
    ) -> Any:
        if app is None:
            return self._call(
                method, f"projects/{project}/context", body, organization, **query
            )

        return self._call(
            method,
            f"projects/{project}/apps/{app}/context",
            body,
            organization,
            **query,
        )

    def _entry(
        self,
        method: str,
        project: str,
        app: str | None,
        entry: str,
        body: dict | None,
        organization: str | None,
    ) -> Any:
        if app is None:
            return self._call(
                method, f"projects/{project}/context/{entry}", body, organization
            )

        return self._call(
            method,
            f"projects/{project}/apps/{app}/context/{entry}",
            body,
            organization,
        )

    def context_entries(
        self,
        project: str,
        app: str | None = None,
        q: str | None = None,
        tag: str | None = None,
        organization: str | None = None,
    ) -> ContextEntries:
        query = {k: v for k, v in (("q", q), ("tag", tag)) if v}

        return _as(
            ContextEntries,
            self._entries("GET", project, app, None, organization, **query),
        )

    def context_entry(
        self,
        project: str,
        entry: str,
        app: str | None = None,
        organization: str | None = None,
    ) -> ContextEntry:
        return _as(
            ContextEntry, self._entry("GET", project, app, entry, None, organization)
        )

    def create_context_entry(
        self,
        project: str,
        body: dict,
        app: str | None = None,
        organization: str | None = None,
    ) -> ContextEntry:
        return _as(
            ContextEntry, self._entries("POST", project, app, body, organization)
        )

    def update_context_entry(
        self,
        project: str,
        entry: str,
        body: dict,
        app: str | None = None,
        organization: str | None = None,
    ) -> ContextEntry:
        return _as(
            ContextEntry, self._entry("PATCH", project, app, entry, body, organization)
        )

    def delete_context_entry(
        self,
        project: str,
        entry: str,
        app: str | None = None,
        organization: str | None = None,
    ) -> None:
        self._entry("DELETE", project, app, entry, None, organization)

    def context_proposals(
        self, project: str, app: str, organization: str | None = None
    ) -> ContextProposals:
        return _as(
            ContextProposals,
            self._call(
                "GET",
                f"projects/{project}/apps/{app}/context/proposals",
                None,
                organization,
            ),
        )

    def save_context_proposal(
        self,
        project: str,
        app: str,
        entry: str,
        body: dict,
        organization: str | None = None,
    ) -> ContextEntry:
        return _as(
            ContextEntry,
            self._call(
                "POST",
                f"projects/{project}/apps/{app}/context/proposals/{entry}/save",
                body,
                organization,
            ),
        )

    def discard_context_proposal(
        self, project: str, app: str, entry: str, organization: str | None = None
    ) -> None:
        self._call(
            "DELETE",
            f"projects/{project}/apps/{app}/context/proposals/{entry}",
            None,
            organization,
        )
