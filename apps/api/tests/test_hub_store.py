"""Hub tables and stores: scope columns, unique slugs, immutable versions, deduplicated blobs and the 0068 migration."""

from __future__ import annotations

from sqlalchemy import event, inspect, text
from sqlalchemy.exc import IntegrityError

from action_platform.testing.fixtures import TempCase
from app.core.db import Database
from app.modules.hub.models import HubBlob, HubItem, ImmutableVersion, Kind
from app.modules.hub.repositories import (
    DatabaseBlobStore,
    InstallStore,
    ItemStore,
    Owner,
    Release,
    VersionStore,
    digest,
)

HUB_TABLES = {"hub_item", "hub_blob", "hub_version", "hub_install"}
ROWS = (
    "INSERT INTO organization (id, name, slug, created_at) VALUES ('o1', 'Acme', 'acme', CURRENT_TIMESTAMP)",
    "INSERT INTO project (id, organization_id, name, slug, created_at) VALUES ('p1', 'o1', 'Web', 'web', CURRENT_TIMESTAMP)",
    "INSERT INTO app (id, project_id, registry_id, name, created_at) VALUES ('a1', 'p1', 'r1', 'api', CURRENT_TIMESTAMP)",
)
ORG = Owner("o1")
PROJECT = Owner("o1", project_id="p1")
APP = Owner("o1", project_id="p1", app_id="a1")


class HubCase(TempCase):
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

    def item(self, s, owner: Owner = ORG, slug: str = "deploy") -> HubItem:
        return ItemStore(s).create(owner, Kind.SKILL, slug, slug, "u1")

    def versions(self, s) -> VersionStore:
        return VersionStore(s, DatabaseBlobStore(s))


class ItemTest(HubCase):
    def test_each_owner_gets_its_scope_and_owner_columns(self):
        with self.db.session() as s:
            rows = [self.item(s, owner) for owner in (ORG, PROJECT, APP)]

            self.assertEqual(
                [(r.scope, r.project_id, r.app_id, r.owner_id) for r in rows],
                [
                    ("organization", None, None, "o1"),
                    ("project", "p1", None, "p1"),
                    ("app", "p1", "a1", "a1"),
                ],
            )

    def test_the_same_slug_is_allowed_once_per_owner(self):
        with self.db.session() as s:
            for owner in (ORG, PROJECT, APP):
                self.item(s, owner)

        for owner in (ORG, PROJECT, APP):
            with (
                self.subTest(owner=owner),
                self.assertRaises(IntegrityError),
                self.db.session() as s,
            ):
                self.item(s, owner)

    def test_another_kind_may_reuse_a_slug(self):
        with self.db.session() as s:
            self.item(s)
            other = ItemStore(s).create(ORG, Kind.PLUGIN, "deploy", "deploy", None)

            self.assertEqual(other.kind, "plugin")

    def test_inconsistent_scope_columns_are_refused(self):
        bad = (
            {"scope": "organization", "project_id": "p1", "owner_id": "p1"},
            {"scope": "project", "owner_id": "o1"},
            {"scope": "app", "app_id": "a1", "owner_id": "a1"},
            {"scope": "project", "project_id": "p1", "owner_id": "o1"},
        )

        for columns in bad:
            with (
                self.subTest(columns=columns),
                self.assertRaises(IntegrityError),
                self.db.session() as s,
            ):
                s.add(
                    HubItem(
                        id="i1",
                        organization_id="o1",
                        kind="skill",
                        slug="x",
                        name="x",
                        **columns,
                    )
                )
                s.flush()

    def test_find_filters_and_hides_archived_items(self):
        with self.db.session() as s:
            store = ItemStore(s)
            self.item(s, ORG, "a")
            store.archive(self.item(s, PROJECT, "b"))

            self.assertEqual([r.slug for r in store.find("o1")], ["a"])
            self.assertEqual(
                [r.slug for r in store.find("o1", archived=True)], ["a", "b"]
            )
            self.assertEqual(store.find("o2"), [])


class VersionTest(HubCase):
    def test_versions_sharing_content_share_one_blob(self):
        with self.db.session() as s:
            item = self.item(s)
            first = self.versions(s).create(item.id, Release("1.0.0"), b"same", "u1")
            second = self.versions(s).create(item.id, Release("1.0.1"), b"same", "u1")

            self.assertEqual(first.blob_sha256, digest(b"same"))
            self.assertEqual(first.blob_sha256, second.blob_sha256)
            self.assertEqual(s.query(HubBlob).count(), 1)
            self.assertEqual(DatabaseBlobStore(s).used("o1"), 4)
            self.assertEqual(self.versions(s).content(first), b"same")

    def test_a_version_number_is_unique_per_item(self):
        with self.db.session() as s:
            item_id = self.item(s).id
            self.versions(s).create(item_id, Release("1.0.0"), b"a", None)

        with self.assertRaises(IntegrityError), self.db.session() as s:
            self.versions(s).create(item_id, Release("1.0.0"), b"b", None)

    def test_a_version_is_immutable_but_can_be_yanked(self):
        with self.db.session() as s:
            item = self.item(s)
            row = self.versions(s).create(item.id, Release("1.0.0"), b"a", None)
            self.versions(s).yank(row)

            self.assertIsNotNone(row.yanked_at)
            row.changelog = "rewritten"

            with self.assertRaises(ImmutableVersion):
                s.flush()

            s.rollback()

    def test_listing_versions_never_reads_blob_content(self):
        statements: list[str] = []

        def record(_conn, _cursor, statement, *_args):
            statements.append(statement)

        with self.db.session() as s:
            item = self.item(s)
            self.versions(s).create(item.id, Release("1.0.0"), b"x" * 64, None)
            s.commit()
            s.expunge_all()
            event.listen(self.db.engine, "before_cursor_execute", record)

            try:
                rows = self.versions(s).find(item.id)
                self.assertEqual(rows[0].size, 64)
                self.assertEqual(rows[0].blob_sha256, digest(b"x" * 64))
            finally:
                event.remove(self.db.engine, "before_cursor_execute", record)

        self.assertTrue(statements)
        self.assertFalse([q for q in statements if "content" in q])

    def test_installs_are_recorded_per_version(self):
        with self.db.session() as s:
            item = self.item(s)
            row = self.versions(s).create(item.id, Release("1.0.0"), b"a", None)
            InstallStore(s).record(row.id, "claude", "u1")

            self.assertEqual(
                [(i.target, i.installed_by) for i in InstallStore(s).of(row.id)],
                [("claude", "u1")],
            )


class MigrationTest(HubCase):
    def tables(self) -> set[str]:
        with self.db.engine.connect() as c:
            return set(inspect(c).get_table_names()) & HUB_TABLES

    def test_upgrade_creates_and_downgrade_drops_the_hub_tables(self):
        from alembic import command

        self.assertEqual(self.tables(), HUB_TABLES)
        command.downgrade(self.db.config(), "0067")
        self.assertEqual(self.tables(), set())
        command.upgrade(self.db.config(), "head")
        self.assertEqual(self.tables(), HUB_TABLES)
