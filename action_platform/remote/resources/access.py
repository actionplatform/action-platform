"""Service access: audit, who has what, sync, grant, revoke, offboard."""

from __future__ import annotations

import urllib.parse

from action_platform.core.service_access.models import Audit, Plan, Who
from action_platform.remote.resources.base import (
    Resource,
    _as,
    _flag,
    _segment,
)


class AccessAPI(Resource):
    def access_audit(
        self, service: str | None = None, organization: str | None = None
    ) -> Audit:
        return _as(
            Audit,
            self._call("GET", "access/audit", None, organization, service=service),
        )

    def access_who(
        self,
        person: str | None = None,
        service: str | None = None,
        organization: str | None = None,
    ) -> Who:
        return _as(
            Who,
            self._call(
                "GET",
                "access/grants",
                None,
                organization,
                person=person,
                service=service,
            ),
        )

    def access_sync(
        self,
        service: str | None = None,
        apply: bool = False,
        reimport: bool = False,
        links: dict[str, dict[str, str]] | None = None,
        organization: str | None = None,
    ) -> Plan:
        body = {
            "service": service,
            "apply": apply,
            "reimport": reimport,
            "links": links,
        }

        return _as(Plan, self._call("POST", "access/syncs", body, organization))

    def access_grant(
        self,
        person: str,
        service: str,
        resource: str,
        level: str,
        account: str | None = None,
        apply: bool = False,
        organization: str | None = None,
    ) -> Plan:
        body = {
            "service": service,
            "resource": resource,
            "level": level,
            "account": account,
            "apply": apply,
        }

        return _as(
            Plan,
            self._call(
                "POST", f"access/people/{_segment(person)}/grants", body, organization
            ),
        )

    def access_revoke(
        self,
        person: str,
        service: str,
        resource: str,
        apply: bool = False,
        organization: str | None = None,
    ) -> Plan:
        path = (
            f"access/people/{_segment(person)}/grants/{_segment(service)}/"
            f"{urllib.parse.quote(resource, safe='/')}"
        )

        return _as(
            Plan,
            self._call("DELETE", path, None, organization, apply=_flag(apply)),
        )

    def access_offboard(
        self,
        person: str,
        apply: bool = False,
        remove_from_platform: bool = False,
        organization: str | None = None,
    ) -> Plan:
        return _as(
            Plan,
            self._call(
                "DELETE",
                f"access/people/{_segment(person)}",
                None,
                organization,
                apply=_flag(apply),
                remove_from_platform=_flag(remove_from_platform),
            ),
        )
