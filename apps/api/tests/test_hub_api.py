"""The hub routes: who sees an item at the organization, a project or an app, who publishes, what a token's scope allows, and what an upload must be."""

from __future__ import annotations

import io
import unittest
import zipfile

from tests.hub_support import SLUG, archive, upload
from tests.roles import RoleCase
from tests.support import plug_plugins_index

try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None

PUBLISHERS = ("owner", "admin", "maintainer", "deployer", "developer")


@unittest.skipUnless(TestClient, "fastapi is not installed")
class HubCase(RoleCase):
    def setUp(self):
        super().setUp()
        plug_plugins_index(self)
        self.register()
        self.as_role("owner")

    def create(self, headers: dict | None = None, **body):
        return self.client.post(
            "/api/v1/hub/items",
            json={"kind": "skill", "slug": SLUG, "name": "Deploy checks", **body},
            headers=headers or self.h(),
        )

    def item(self, **body) -> str:
        res = self.create(**body)
        assert res.status_code == 201, res.text

        return res.json()["id"]

    def publish(self, item_id: str, headers: dict | None = None, **body):
        return self.client.post(
            f"/api/v1/hub/items/{item_id}/versions",
            json=upload(**body),
            headers=headers or self.h(),
        )

    def published(self, **owner) -> str:
        item_id = self.item(**owner)
        res = self.publish(item_id)
        assert res.status_code == 201, res.text

        return item_id

    def listed(self, headers: dict | None = None, **query) -> list[str]:
        res = self.client.get(
            "/api/v1/hub/items", params=query, headers=headers or self.h()
        )
        assert res.status_code == 200, res.text

        return [item["id"] for item in res.json()["items"]]

    def audit(self) -> list[str]:
        from app.services.organization import AuditTrail

        with self.app.state.db.session() as s:
            page = AuditTrail(s).page(self.org["id"], 1, 100)

        return [row.kind for row in page.items]

    def installs(self) -> int:
        from sqlalchemy import func, select

        from app.modules.hub.models import HubInstall

        with self.app.state.db.session() as s:
            return s.scalar(select(func.count()).select_from(HubInstall)) or 0


class VisibilityTest(HubCase):
    def test_another_organization_does_not_see_the_item(self):
        item_id = self.published()
        bob = self.outsider()

        self.assertNotIn(item_id, self.listed(self.h(bob)))
        self.assertEqual(
            self.client.get(
                f"/api/v1/hub/items/{item_id}", headers=self.h(bob)
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/hub/items/{item_id}/versions/1.0.0/download",
                headers=self.h(bob),
            ).status_code,
            404,
        )

    def test_another_organization_never_changes_or_installs_the_item(self):
        item_id = self.published()
        bob = self.outsider()
        path = f"/api/v1/hub/items/{item_id}"
        body = {"target": "claude"}
        calls = [
            self.publish(item_id, self.h(bob), version="2.0.0"),
            self.client.post(f"{path}/versions/1.0.0/yank", headers=self.h(bob)),
            self.client.post(f"{path}/install:preview", json=body, headers=self.h(bob)),
            self.client.post(f"{path}/install", json=body, headers=self.h(bob)),
        ]

        self.assertEqual([res.status_code for res in calls], [404] * 4)
        self.assertEqual(self.installs(), 0)

    def test_each_role_sees_what_it_reaches(self):
        organization = self.published()
        project = self.published(project_id="p1")
        app = self.published(project_id="p1", app_id="a1")

        for role in ("owner", "viewer", "teamless"):
            with self.subTest(role=role):
                self.as_role(role)
                expected = {organization}

                if role != "teamless":
                    expected |= {project, app}

                self.assertEqual(set(self.listed()), expected)

    def test_filters_and_detail(self):
        item_id = self.published()

        self.assertEqual(
            self.listed(kind="skill", q="deploy", target="claude"), [item_id]
        )
        self.assertEqual(self.listed(kind="asset"), [])
        self.assertEqual(self.listed(target="cursor"), [])

        detail = self.client.get(
            f"/api/v1/hub/items/{item_id}", headers=self.h()
        ).json()

        self.assertEqual(detail["latest"], "1.0.0")
        self.assertEqual(detail["quality_score"], 100)
        self.assertEqual([v["version"] for v in detail["versions"]], ["1.0.0"])

    def test_download_answers_the_archive_with_its_digest(self):
        item_id = self.published()
        res = self.client.get(
            f"/api/v1/hub/items/{item_id}/versions/1.0.0/download", headers=self.h()
        )

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.content, archive())
        self.assertIn("SKILL.md", zipfile.ZipFile(io.BytesIO(res.content)).namelist())
        self.assertEqual(len(res.headers["x-content-sha256"]), 64)


class PublishPermissionTest(HubCase):
    def test_a_viewer_cannot_publish(self):
        item_id = self.item(project_id="p1")
        self.as_role("viewer")

        self.assertEqual(self.create(project_id="p1", slug="other").status_code, 403)
        self.assertEqual(self.publish(item_id).status_code, 403)

    def test_developer_and_up_publish_on_a_project_only_admins_on_the_organization(
        self,
    ):
        for role in ("owner", "admin", "maintainer", "deployer", "developer", "viewer"):
            with self.subTest(role=role):
                self.as_role(role)
                on_project = self.create(project_id="p1", slug=f"p-{role}")
                on_org = self.create(slug=f"o-{role}")

                self.assertEqual(
                    on_project.status_code, 201 if role in PUBLISHERS else 403
                )
                self.assertEqual(
                    on_org.status_code, 201 if role in ("owner", "admin") else 403
                )

    def test_a_token_without_hub_publish_gets_403(self):
        item_id = self.item()
        read = self.h(self.token("read"))
        write = self.h(self.token("read write"))

        self.assertEqual(self.publish(item_id, headers=read).status_code, 403)
        self.assertEqual(self.create(headers=read, slug="other").status_code, 403)
        self.assertIn(item_id, self.listed(read))
        self.assertEqual(self.publish(item_id, headers=write).status_code, 201)

    def test_yank_takes_hub_admin(self):
        item_id = self.published(project_id="p1")
        self.as_role("developer")
        path = f"/api/v1/hub/items/{item_id}/versions/1.0.0/yank"

        self.assertEqual(self.client.post(path, headers=self.h()).status_code, 403)

        self.as_role("maintainer")
        res = self.client.post(path, headers=self.h())

        self.assertEqual(res.status_code, 200, res.text)
        self.assertIsNotNone(res.json()["yanked_at"])
        self.assertIn("hub.yanked", self.audit())

    def test_the_detail_says_who_may_yank(self):
        item_id = self.published(project_id="p1")
        path = f"/api/v1/hub/items/{item_id}"

        for role, expected in (
            ("developer", False),
            ("maintainer", True),
            ("owner", True),
        ):
            with self.subTest(role=role):
                self.as_role(role)
                res = self.client.get(path, headers=self.h())

                self.assertEqual(res.json()["can_yank"], expected, res.text)


class UploadTest(HubCase):
    def test_semver_must_increase_and_a_version_is_immutable(self):
        item_id = self.published()

        self.assertEqual(self.publish(item_id).status_code, 409)
        self.assertEqual(self.publish(item_id, version="0.9.0").status_code, 409)
        self.assertEqual(self.publish(item_id, version="one").status_code, 400)
        self.assertEqual(self.publish(item_id, version="1.1.0").status_code, 201)

    def test_path_traversal_is_rejected(self):
        item_id = self.item()
        content = archive(**{"../escape.md": b"x"})

        res = self.publish(item_id, content=content)

        self.assertEqual(res.status_code, 400)
        self.assertIn("escapes", res.text)

    def test_a_score_below_the_minimum_is_rejected_with_the_report(self):
        from app.modules.hub.services import pack
        from tests.hub_support import skill

        item_id = self.item()
        weak = pack(skill(body="# Deploy\n\nTODO\n"))

        res = self.publish(item_id, content=weak)
        detail = res.json()["detail"]

        self.assertEqual(res.status_code, 422)
        self.assertEqual(detail["code"], "hub_quality")
        self.assertLess(detail["report"]["score"], 70)
        self.assertIn(
            "no-placeholder", [f["rule"] for f in detail["report"]["findings"]]
        )

    def test_a_wrong_digest_or_an_oversize_package_is_refused(self):
        item_id = self.item()

        self.assertEqual(self.publish(item_id, sha256="0" * 64).status_code, 400)

        big = archive(**{"references/blob.bin": bytes(range(256)) * 5000})

        self.assertEqual(self.publish(item_id, content=big).status_code, 413)

    def test_an_upload_above_the_gate_body_limit_reaches_the_hub(self):
        from app.api.gate import MAX_BODY

        item_id = self.item()
        res = self.publish(item_id, content=bytes(MAX_BODY + 1))

        self.assertEqual(res.status_code, 413)
        self.assertEqual(res.json()["detail"]["code"], "hub_too_large")

    def test_publish_is_audited(self):
        self.published()

        self.assertIn("hub.published", self.audit())


class InstallTest(HubCase):
    def test_preview_writes_nothing_and_install_records_it(self):
        item_id = self.published()
        body = {"target": "claude"}
        path = f"/api/v1/hub/items/{item_id}"

        preview = self.client.post(
            f"{path}/install:preview", json=body, headers=self.h()
        )

        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertTrue(preview.json()["dry_run"])
        self.assertIn("SKILL.md", preview.json()["files"])
        self.assertEqual(self.installs(), 0)
        self.assertNotIn("hub.installed", self.audit())

        done = self.client.post(f"{path}/install", json=body, headers=self.h())

        self.assertEqual(done.status_code, 201, done.text)
        self.assertFalse(done.json()["dry_run"])
        self.assertEqual(self.installs(), 1)
        self.assertIn("hub.installed", self.audit())

    def test_a_yanked_version_is_not_installable(self):
        item_id = self.published()
        path = f"/api/v1/hub/items/{item_id}"
        self.client.post(f"{path}/versions/1.0.0/yank", headers=self.h())

        pinned = self.client.post(
            f"{path}/install",
            json={"target": "claude", "version": "1.0.0"},
            headers=self.h(),
        )
        latest = self.client.post(
            f"{path}/install", json={"target": "claude"}, headers=self.h()
        )

        self.assertEqual(pinned.status_code, 409)
        self.assertEqual(pinned.json()["detail"]["code"], "hub_yanked")
        self.assertEqual(latest.status_code, 404)


if __name__ == "__main__":
    unittest.main()


INDEX = {
    "plugins": [
        {
            "name": "dokploy",
            "description": "Deploy to Dokploy",
            "latest": "0.9.1",
            "tags": ["docker"],
        },
        {"name": "sentry", "description": "Errors to Sentry", "latest": "1.0.0"},
        {"description": "no name"},
    ]
}


class OfficialPluginsTest(HubCase):
    def setUp(self):
        super().setUp()
        plug_plugins_index(self, INDEX)

    def test_the_index_is_listed_as_read_only_plugins(self):
        res = self.client.get("/api/v1/hub/items", headers=self.h())
        official = [item for item in res.json()["items"] if item["read_only"]]

        self.assertEqual(
            [item["id"] for item in official],
            ["plugins-index:dokploy", "plugins-index:sentry"],
        )
        self.assertEqual(official[0]["kind"], "plugin")
        self.assertEqual(official[0]["source"], "plugins-index")
        self.assertEqual(official[0]["latest"], "0.9.1")
        self.assertEqual({item["scope"] for item in official}, {"official"})

    def test_filters_apply_to_the_official_plugins(self):
        self.assertEqual(self.listed(q="docker"), ["plugins-index:dokploy"])
        self.assertEqual(self.listed(kind="skill"), [])
        self.assertEqual(self.listed(scope="project"), [])
        self.assertEqual(self.listed(scope="organization"), [])
        self.assertEqual(
            self.listed(scope="official"),
            ["plugins-index:dokploy", "plugins-index:sentry"],
        )
        self.assertEqual(self.listed(target="claude"), [])

    def test_an_official_plugin_reads_but_takes_no_version(self):
        detail = self.client.get(
            "/api/v1/hub/items/plugins-index:sentry", headers=self.h()
        )

        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["versions"], [])
        self.assertTrue(detail.json()["read_only"])
        self.assertEqual(self.publish("plugins-index:sentry").status_code, 404)
