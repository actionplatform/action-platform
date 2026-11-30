"""What a route reads of the rows a service hands it: identity fields, never the persistence model."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol


class OrganizationRef(Protocol):
    @property
    def id(self) -> str: ...

    @property
    def name(self) -> str: ...

    @property
    def slug(self) -> str: ...


class ProjectRef(Protocol):
    @property
    def id(self) -> str: ...

    @property
    def organization_id(self) -> str: ...

    @property
    def name(self) -> str: ...

    @property
    def slug(self) -> str: ...

    @property
    def team_id(self) -> str | None: ...


class SessionRef(Protocol):
    @property
    def id(self) -> str: ...

    @property
    def token(self) -> str: ...

    @property
    def user_id(self) -> str: ...

    @property
    def expires_at(self) -> datetime: ...

    @property
    def created_at(self) -> datetime: ...

    @property
    def updated_at(self) -> datetime: ...

    @property
    def ip_address(self) -> str | None: ...

    @property
    def user_agent(self) -> str | None: ...

    @property
    def active_organization_id(self) -> str | None: ...


class DeviceCodeRef(Protocol):
    @property
    def status(self) -> str: ...

    @property
    def scope(self) -> str | None: ...

    @property
    def client_id(self) -> str | None: ...

    @property
    def expires_at(self) -> datetime: ...


class ApiTokenRef(Protocol):
    @property
    def id(self) -> str: ...

    @property
    def name(self) -> str: ...

    @property
    def scope(self) -> str: ...

    @property
    def organization_id(self) -> str | None: ...

    @property
    def project_id(self) -> str | None: ...

    @property
    def app_id(self) -> str | None: ...

    @property
    def created_at(self) -> datetime: ...

    @property
    def expires_at(self) -> datetime: ...

    @property
    def last_used_at(self) -> datetime | None: ...
