"""The projects listing carries each app's CI kind when asked, the same kind the app's CI link reads."""

from __future__ import annotations

import unittest

from tests.test_access import GateCase, TestClient


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ProjectsCiKindTest(GateCase):
    def apps(self, query: str = "") -> list[dict]:
        res = self.client.get(f"/api/v1/projects{query}", headers=self.h())
        self.assertEqual(res.status_code, 200, res.text)

        return [a for p in res.json() for a in p["apps"]]

    def link_jenkins(self) -> str:
        host = self.client.post(
            "/api/v1/ci-hosts",
            json={
                "kind": "jenkins",
                "base_url": "https://ci.acme.io/",
                "token": "tok",
                "username": "ada",
            },
            headers=self.h(),
        ).json()["id"]
        res = self.client.put(
            "/api/v1/projects/p1/apps/a1/ci",
            json={"ci_host_id": host, "job": "team/app/main"},
            headers=self.h(),
        )
        self.assertEqual(res.status_code, 200, res.text)

        return host

    def test_the_listing_leaves_the_kind_out_unless_asked(self):
        self.register()

        self.assertEqual([a["ci"] for a in self.apps()], [None])

    def test_an_app_without_ci_says_none(self):
        self.register()

        self.assertEqual([a["ci"] for a in self.apps("?ci=true")], ["none"])

    def test_a_linked_app_names_its_ci_kind(self):
        self.register()
        self.link_jenkins()

        self.assertEqual([a["ci"] for a in self.apps("?ci=true")], ["jenkins"])

    def test_the_kind_is_the_one_the_ci_link_reads(self):
        self.register()
        self.link_jenkins()

        link = self.client.get("/api/v1/projects/p1/apps/a1/ci", headers=self.h())

        self.assertEqual(link.json()["link"]["kind"], self.apps("?ci=true")[0]["ci"])

    def test_a_host_that_is_gone_reads_none(self):
        self.register()
        host = self.link_jenkins()
        self.client.delete(f"/api/v1/ci-hosts/{host}", headers=self.h())

        self.assertEqual([a["ci"] for a in self.apps("?ci=true")], ["none"])


class Rows:
    def __init__(self, **kwargs) -> None:
        self.__dict__.update(kwargs)


class Directory:
    def __init__(self) -> None:
        self.asked = []

    def ci_hosts_of(self, organization_id):
        return [Rows(id="c1", kind="jenkins")]

    def hosts_of(self, organization_id):
        return [Rows(id="h1", kind="github"), Rows(id="h2", kind="gitea")]


class KindsTest(unittest.TestCase):
    def service(self):
        from app.services.ci.service import CiService

        service = CiService.__new__(CiService)
        service.directory = Directory()
        service.kind_of = lambda org, app: f"asked:{app.id}"

        return service

    def test_each_app_reads_its_ci_host_or_its_source_host(self):
        apps = [
            Rows(id="a1", ci_host_id="c1", source_host_id="h1"),
            Rows(id="a2", ci_host_id="gone", source_host_id="h1"),
            Rows(id="a3", ci_host_id=None, source_host_id="h1"),
            Rows(id="a4", ci_host_id=None, source_host_id="h2"),
        ]

        self.assertEqual(
            self.service().kinds("o1", apps),
            {"a1": "jenkins", "a2": "none", "a3": "github_actions", "a4": "none"},
        )

    def test_an_app_without_a_connected_source_host_is_resolved_alone(self):
        apps = [Rows(id="a5", ci_host_id=None, source_host_id=None)]

        self.assertEqual(self.service().kinds("o1", apps), {"a5": "asked:a5"})
