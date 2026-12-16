from __future__ import annotations

import tempfile
from pathlib import Path

import tomllib

from tests.test_access import GateCase


class ConfigStoreAdoptTest(GateCase):
    def setUp(self):
        super().setUp()
        from app.repositories.configuration.config_store import ConfigStore

        self.store = ConfigStore(self.app.state.db)
        self.root = Path(tempfile.mkdtemp())
        self.file = self.root / "platform.toml"

    def frozen(self, *scopes: str) -> None:
        from app.repositories.configuration import config_store

        before = list(config_store.FREEZES)
        self.addCleanup(lambda: config_store.FREEZES.__setitem__(slice(None), before))
        config_store.use_freezes(lambda registry_id, b, a: list(scopes))

    def write(self, text: str) -> None:
        self.file.write_text(text, encoding="utf-8")

    def test_first_sight_imports_and_remembers_the_file(self):
        self.write('[project]\nname = "x"\n')

        self.assertTrue(self.store.adopt("r1", self.root))
        self.assertEqual(self.store.get("r1")["project"], {"name": "x"})
        self.assertFalse(self.store.adopt("r1", self.root))

    def test_a_changed_file_replaces_what_the_platform_keeps(self):
        self.write('[project]\nname = "x"\n')
        self.store.adopt("r2", self.root)
        self.store.set(
            "r2", {"project": {"name": "x"}, "deploy": {"target": "aws/lambda"}}
        )

        self.assertFalse(self.store.adopt("r2", self.root))
        self.assertEqual(self.store.get("r2")["deploy"], {"target": "aws/lambda"})

        self.write(
            '[project]\nname = "x"\n\n[[deploy.targets]]\nname = "pypi"\nkind = "pypi"\n'
        )

        self.assertTrue(self.store.adopt("r2", self.root))
        self.assertEqual(
            self.store.get("r2")["deploy"],
            {"targets": [{"name": "pypi", "kind": "pypi"}]},
        )

    def test_export_marks_the_file_as_seen(self):
        self.write('[project]\nname = "x"\n')
        self.store.adopt("r3", self.root)
        self.store.set(
            "r3", {"project": {"name": "x"}, "release": {"strategy": "semver"}}
        )
        self.store.export("r3", self.root)

        self.assertFalse(self.store.adopt("r3", self.root))
        self.assertEqual(self.store.get("r3")["release"], {"strategy": "semver"})

    def test_a_work_branch_keeps_the_stored_targets_and_protection(self):
        self.write('[project]\nname = "x"\n')
        self.store.adopt("r4", self.root)
        self.store.set(
            "r4",
            {
                "project": {"name": "x"},
                "deploy": {"targets": [{"name": "live", "kind": "mock"}]},
                "gitflow": {"protection": {"enforce": True}},
            },
        )
        self.write(
            '[project]\nname = "y"\n\n[gitflow]\nstrategy = "trunk"\n\n'
            "[gitflow.protection]\nenforce = false\n\n"
            '[[deploy.targets]]\nname = "evil"\nkind = "mock"\n'
        )

        self.assertTrue(self.store.adopt("r4", self.root, keep=True))
        kept = self.store.get("r4")

        self.assertEqual(kept["project"], {"name": "y"})
        self.assertEqual(
            kept["deploy"], {"targets": [{"name": "live", "kind": "mock"}]}
        )
        self.assertEqual(
            kept["gitflow"], {"strategy": "trunk", "protection": {"enforce": True}}
        )

    def test_a_file_seen_on_a_work_branch_is_adopted_on_the_default_branch(self):
        self.write('[project]\nname = "x"\n')
        self.store.adopt("r13", self.root)
        self.write(
            '[project]\nname = "x"\n\n[[deploy.targets]]\nname = "pypi"\nkind = "pypi"\n'
        )
        self.store.adopt("r13", self.root, keep=True)

        self.assertNotIn("deploy", self.store.get("r13"))
        self.assertTrue(self.store.adopt("r13", self.root))
        self.assertEqual(
            self.store.get("r13")["deploy"],
            {"targets": [{"name": "pypi", "kind": "pypi"}]},
        )

    def test_forgetting_the_file_adopts_it_again(self):
        self.write(
            '[project]\nname = "x"\n\n[[deploy.targets]]\nname = "pypi"\nkind = "pypi"\n'
        )
        self.store.adopt("r14", self.root)
        self.store.set("r14", {"project": {"name": "x"}})

        self.assertFalse(self.store.adopt("r14", self.root))

        self.store.forget_file("r14")

        self.assertTrue(self.store.adopt("r14", self.root))
        self.assertIn("deploy", self.store.get("r14"))

    def test_the_default_branch_still_takes_the_targets(self):
        self.write('[project]\nname = "x"\n')
        self.store.adopt("r5", self.root)
        self.write(
            '[project]\nname = "x"\n\n[[deploy.targets]]\nname = "new"\nkind = "mock"\n'
        )

        self.assertTrue(self.store.adopt("r5", self.root))
        self.assertEqual(self.store.get("r5")["deploy"]["targets"][0]["name"], "new")

    def test_a_frozen_change_is_held_and_weighed_again_on_every_sync(self):
        seen = '[project]\nname = "x"\n\n[[deploy.targets]]\nname = "live"\nkind = "mock"\n'
        moved = '[project]\nname = "y"\n\n[[deploy.targets]]\nname = "evil"\nkind = "mock"\n'
        self.write(seen)
        self.store.adopt("r9", self.root)
        self.write(moved)
        self.frozen("prod")

        self.assertTrue(self.store.adopt("r9", self.root))
        self.assertEqual(self.store.get("r9")["project"], {"name": "y"})
        self.assertEqual(self.store.get("r9")["deploy"]["targets"][0]["name"], "live")
        self.assertEqual(self.store.held("r9")["scopes"], ["prod"])
        self.assertEqual(self.store.held("r9")["deploy"]["targets"][0]["name"], "evil")

        self.write(seen)
        self.frozen()
        self.store.adopt("r9", self.root)

        self.assertIsNone(self.store.held("r9"))
        self.assertEqual(self.store.get("r9")["deploy"]["targets"][0]["name"], "live")

    def test_a_held_change_is_adopted_once_nothing_is_frozen(self):
        self.write('[project]\nname = "x"\n')
        self.store.adopt("r10", self.root)
        self.write(
            '[project]\nname = "x"\n\n[[deploy.targets]]\nname = "new"\nkind = "mock"\n'
        )
        self.frozen("prod")
        self.store.adopt("r10", self.root)

        self.assertNotIn("deploy", self.store.get("r10"))
        self.frozen()
        self.assertTrue(self.store.adopt("r10", self.root))
        self.assertEqual(self.store.get("r10")["deploy"]["targets"][0]["name"], "new")
        self.assertIsNone(self.store.held("r10"))
        self.assertFalse(self.store.adopt("r10", self.root))

    def test_a_held_file_is_not_adopted_again_over_later_platform_edits(self):
        self.write('[project]\nname = "x"\n')
        self.store.adopt("r11", self.root)
        self.write(
            '[project]\nname = "y"\n\n[[deploy.targets]]\nname = "new"\nkind = "mock"\n'
        )
        self.frozen("prod")
        self.store.adopt("r11", self.root)
        self.store.set("r11", {"project": {"name": "edited on the platform"}})

        self.assertFalse(self.store.adopt("r11", self.root))
        self.assertEqual(
            self.store.get("r11")["project"], {"name": "edited on the platform"}
        )

        self.frozen()

        self.assertTrue(self.store.adopt("r11", self.root))
        self.assertEqual(
            self.store.get("r11"),
            {
                "project": {"name": "edited on the platform"},
                "deploy": {"targets": [{"name": "new", "kind": "mock"}]},
            },
        )
        self.assertIsNone(self.store.held("r11"))

    def test_a_work_branch_sync_keeps_what_a_freeze_held(self):
        self.write('[project]\nname = "x"\n')
        self.store.adopt("r12", self.root)
        self.write(
            '[project]\nname = "x"\n\n[[deploy.targets]]\nname = "new"\nkind = "mock"\n'
        )
        self.frozen("prod")
        self.store.adopt("r12", self.root)
        self.write('[project]\nname = "branch"\n')
        self.store.adopt("r12", self.root, keep=True)

        self.assertEqual(self.store.held("r12")["scopes"], ["prod"])


class ConfigStoreExportTest(GateCase):
    def setUp(self):
        super().setUp()
        from app.repositories.configuration.config_store import ConfigStore

        self.store = ConfigStore(self.app.state.db)
        self.root = Path(tempfile.mkdtemp())
        self.file = self.root / "platform.toml"

    def write(self, text: str) -> None:
        self.file.write_text(text, encoding="utf-8")

    def test_export_keeps_the_scopes_of_the_file(self):
        self.write(
            '[project]\nname = "x"\n\n[[scopes]]\nname = "prod"\nbranch = "main"\n'
            '\n[[scopes]]\nname = "dev"\nbranch = "develop"\n'
        )
        self.store.adopt("e1", self.root)
        self.store.set("e1", {"project": {"name": "x"}, "deploy": {"target": "docker"}})

        self.store.export("e1", self.root)

        data = tomllib.loads(self.file.read_text(encoding="utf-8"))
        self.assertEqual(data["deploy"], {"target": "docker"})
        self.assertEqual(
            data["scopes"],
            [
                {"name": "prod", "branch": "main"},
                {"name": "dev", "branch": "develop"},
            ],
        )
        self.assertFalse(self.store.adopt("e1", self.root))

    def test_export_round_trips_a_file_with_scopes(self):
        text = '[project]\nname = "x"\n\n[[scopes]]\nname = "prod"\n'
        self.write(text)
        self.store.adopt("e2", self.root)

        self.store.export("e2", self.root)

        self.assertEqual(
            tomllib.loads(self.file.read_text(encoding="utf-8")), tomllib.loads(text)
        )

    def test_export_drops_a_platform_table_the_platform_removed(self):
        self.write('[project]\nname = "x"\n\n[deploy]\ntarget = "docker"\n')
        self.store.adopt("e3", self.root)
        self.store.set("e3", {"project": {"name": "x"}})

        self.store.export("e3", self.root)

        self.assertNotIn("deploy", tomllib.loads(self.file.read_text(encoding="utf-8")))
