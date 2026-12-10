"""Publishing, yanking and installing hub versions in the services: limits, semver, quota, the quality gate and what a dry run leaves behind."""

from __future__ import annotations

from sqlalchemy import func, select, text

from action_platform.testing.fixtures import TempCase
from app.core.db import Database
from app.core.errors import Conflict, Invalid, NotFound
from app.modules.hub.models import HubInstall, HubVersion, ImmutableVersion, Kind
from app.modules.hub.schemas import ItemRequest
from app.modules.hub.services import (
    HubCatalog,
    HubInstalls,
    HubPublisher,
    Policy,
    QualityRejected,
    QuotaExceeded,
    TooLarge,
    Upload,
    Yanked,
    pack,
)
from app.services.organization import AuditTrail
from tests.hub_support import SLUG, archive, skill

ROWS = (
    "INSERT INTO organization (id, name, slug, created_at) VALUES ('o1', 'Acme', 'acme', CURRENT_TIMESTAMP)",
    "INSERT INTO project (id, organization_id, name, slug, created_at) VALUES ('p1', 'o1', 'Web', 'web', CURRENT_TIMESTAMP)",
)


class PublishCase(TempCase):
    def setUp(self):
        super().setUp()
        self.db = Database(f"sqlite:///{self.tmp_path / 'ap.db'}")
        self.db.migrate()

        with self.db.engine.begin() as c:
            for statement in ROWS:
                c.execute(text(statement))

    def tearDown(self):
        self.db.dispose()
        super().tearDown()

    def services(self, s, policy: Policy | None = None):
        catalog = HubCatalog(s)
        item = catalog.create(
            "o1", ItemRequest(kind=Kind.SKILL, slug=SLUG, name="Deploy"), "u1"
        )

        return catalog, HubPublisher(s, catalog, policy), item

    def audited(self, s) -> list[str]:
        return [row.kind for row in AuditTrail(s).page("o1", 1, 100).items]


class PublishTest(PublishCase):
    def test_a_version_stores_its_digest_score_manifest_and_audit(self):
        with self.db.session() as s:
            _, publisher, item = self.services(s)
            outcome = publisher.publish(
                item, Upload("1.0.0", archive(), targets=["claude"]), "u1"
            )

            self.assertEqual(outcome.version.quality_score, 100)
            self.assertEqual(outcome.version.size, len(archive()))
            self.assertEqual(len(outcome.version.blob_sha256), 64)
            self.assertIn('"name": "deploy-checks"', outcome.version.manifest)
            self.assertEqual(self.audited(s), ["hub.published"])

    def test_semver_must_increase(self):
        with self.db.session() as s:
            _, publisher, item = self.services(s)
            publisher.publish(item, Upload("1.0.0", archive()), "u1")

            for version in ("1.0.0", "0.9.0"):
                with self.subTest(version=version), self.assertRaises(Conflict):
                    publisher.publish(item, Upload(version, archive(version)), "u1")

            with self.assertRaises(Invalid):
                publisher.publish(item, Upload("next", archive()), "u1")

    def test_the_manifest_version_must_match_the_upload(self):
        with self.db.session() as s:
            _, publisher, item = self.services(s)

            with self.assertRaises(Invalid):
                publisher.publish(item, Upload("2.0.0", archive("1.0.0")), "u1")

    def test_a_published_version_is_immutable(self):
        with self.db.session() as s:
            _, publisher, item = self.services(s)
            row = publisher.publish(item, Upload("1.0.0", archive()), "u1").version
            row.changelog = "rewritten"

            with self.assertRaises(ImmutableVersion):
                s.flush()

            s.rollback()

    def test_a_package_above_the_kind_limit_is_refused(self):
        with self.db.session() as s:
            _, publisher, item = self.services(s, Policy(limits={Kind.SKILL: 64}))

            with self.assertRaises(TooLarge):
                publisher.publish(item, Upload("1.0.0", archive()), "u1")

    def test_the_organization_quota_is_enforced(self):
        with self.db.session() as s:
            _, publisher, item = self.services(s, Policy(quota=len(archive()) - 1))

            with self.assertRaises(QuotaExceeded):
                publisher.publish(item, Upload("1.0.0", archive()), "u1")

    def test_a_score_below_the_minimum_is_rejected_with_the_report(self):
        with self.db.session() as s:
            _, publisher, item = self.services(s, Policy(minimum=101))

            with self.assertRaises(QualityRejected) as caught:
                publisher.publish(item, Upload("1.0.0", archive()), "u1")

            self.assertEqual(caught.exception.report["score"], 100)
            self.assertEqual(caught.exception.report["minimum"], 101)
            self.assertEqual(s.scalar(select(func.count()).select_from(HubVersion)), 0)

    def test_path_traversal_is_rejected_before_anything_is_stored(self):
        with self.db.session() as s:
            _, publisher, item = self.services(s)
            content = pack({**skill(), "../../etc/passwd": b"x"})

            with self.assertRaises(Invalid):
                publisher.publish(item, Upload("1.0.0", content), "u1")

            self.assertEqual(self.audited(s), [])


class InstallServiceTest(PublishCase):
    def test_preview_writes_nothing_and_a_yanked_version_is_not_installable(self):
        with self.db.session() as s:
            catalog, publisher, item = self.services(s)
            installs = HubInstalls(s, catalog)
            publisher.publish(
                item, Upload("1.0.0", archive(), targets=["claude"]), "u1"
            )

            plan = installs.preview(item, "claude", None)

            self.assertTrue(plan.dry_run)
            self.assertEqual(s.scalar(select(func.count()).select_from(HubInstall)), 0)

            with self.assertRaises(Invalid):
                installs.preview(item, "cursor", None)

            installs.install(item, "claude", "1.0.0", "u1")
            publisher.yank(item, "1.0.0", "u1")

            with self.assertRaises(Yanked):
                installs.install(item, "claude", "1.0.0", "u1")

            with self.assertRaises(NotFound):
                installs.preview(item, "claude", None)

            self.assertEqual(
                self.audited(s), ["hub.yanked", "hub.installed", "hub.published"]
            )
