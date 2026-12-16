import json

from app.core.db.models import AppSnapshot, RegistryEntry
from tests.support import ApiCase, counted_queries


class AppsListSnapshotsTest(ApiCase):
    def seed(self, start: int, stop: int) -> None:
        with self.client.app.state.db.session() as s:
            for i in range(start, stop):
                s.add(RegistryEntry(id=f"r{i:02}", name=f"app{i:02}", url=f"u{i}"))
                s.add(
                    AppSnapshot(
                        registry_id=f"r{i:02}",
                        data=json.dumps(
                            {
                                "detail": {
                                    "last_version": f"1.{i}.0",
                                    "project": {"language": "python", "type": "web"},
                                }
                            }
                        ),
                    )
                )

    def listing(self) -> tuple[list[dict], int]:
        with counted_queries(self.client.app.state.db.engine) as statements:
            res = self.client.get("/api/apps")

        self.assertEqual(res.status_code, 200, res.text)

        return res.json(), sum("FROM app_snapshot" in s for s in statements)

    def test_snapshot_reads_do_not_grow_with_the_apps(self):
        self.seed(0, 2)
        _, few = self.listing()

        self.seed(2, 8)
        rows, many = self.listing()

        self.assertEqual(len(rows), 8)
        self.assertEqual(few, 1)
        self.assertEqual(many, 1)

    def test_rows_keep_their_snapshot_summary(self):
        self.seed(0, 3)

        rows, _ = self.listing()
        by_id = {r["id"]: r for r in rows}

        self.assertEqual(sorted(by_id), ["r00", "r01", "r02"])
        self.assertEqual(by_id["r01"]["last_version"], "1.1.0")
        self.assertEqual(by_id["r01"]["language"], "python")

    def test_row_shows_declared_targets_and_latest_tag(self):
        with self.client.app.state.db.session() as s:
            s.add(RegistryEntry(id="x", name="x", url="u"))
            s.add(
                AppSnapshot(
                    registry_id="x",
                    data=json.dumps(
                        {
                            "tags": [
                                "v0.13.3",
                                "v0.13.10",
                                "v0.13.2",
                                "web/v9.0.0",
                                "v0.14.0-rc.1",
                            ],
                            "detail": {
                                "last_version": "0.13.2",
                                "deploy": {
                                    "targets": [
                                        {"name": "pypi", "kind": "pypi"},
                                        {"name": "docs", "kind": "pages"},
                                    ]
                                },
                            },
                        }
                    ),
                )
            )

        rows, _ = self.listing()

        self.assertEqual(rows[0]["last_version"], "0.13.10")
        self.assertEqual(rows[0]["deploy_target"], "pypi, docs")

    def test_row_shows_the_short_form_target(self):
        with self.client.app.state.db.session() as s:
            s.add(RegistryEntry(id="y", name="y", url="u"))
            s.add(
                AppSnapshot(
                    registry_id="y",
                    data=json.dumps({"detail": {"deploy": {"target": "aws/lambda"}}}),
                )
            )

        rows, _ = self.listing()

        self.assertEqual(rows[0]["deploy_target"], "aws/lambda")
